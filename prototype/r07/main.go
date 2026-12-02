// Standalone R07 engineering spike; no third-party Go modules.
package main

import (
	"bytes"
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"os/exec"
	"os/signal"
	"regexp"
	"runtime"
	"strconv"
	"strings"
	"syscall"
	"time"
)

const schema = "recover-invariant.restore.v1"
const maxOutput = 8 * 1024 * 1024
const labelKey = "io.recover-invariant.drill"
const rowsSQL = "SELECT id, observed_s, payload FROM recovery_events ORDER BY id"
const watermarkSQL = "SELECT max(observed_s) FROM recovery_events"
const healthSQL = "SELECT CASE WHEN count(*) = 2 AND sum(id) = 3 THEN 1 ELSE 0 END FROM recovery_events"
const seedSQL = "CREATE TABLE recovery_events(id bigint PRIMARY KEY, observed_s bigint NOT NULL CHECK (observed_s >= 0), payload text NOT NULL); INSERT INTO recovery_events VALUES (1,100,'alpha'),(2,120,'beta');"
const laterSQL = "INSERT INTO recovery_events VALUES (3,180,'gamma');"

var imagePattern = regexp.MustCompile(`^docker\.io/library/postgres@sha256:[0-9a-f]{64}$`)
var localImageID = regexp.MustCompile(`^[0-9a-f]{64}$`)
const imageVariant = "postgres17-alpine3.24-remediation"

type options struct {
	image string
	maxRTO int64
	maxRPO int64
	corrupt bool
}
type evidence struct {
	Schema string `json:"schema"`
	Status string `json:"status"`
	Findings []string `json:"findings"`
	Image string `json:"image,omitempty"`
	ArchiveSHA256 string `json:"archive_sha256,omitempty"`
	RTOms *int64 `json:"rto_ms"`
	SourceWatermark *int64 `json:"source_watermark_s"`
	RestoredWatermark *int64 `json:"restored_watermark_s"`
	DataGap *int64 `json:"synthetic_data_gap_s"`
	RowsMatch *bool `json:"rows_match"`
	HealthOK *bool `json:"health_ok"`
	CleanupVerified *bool `json:"cleanup_verified"`
	PodmanVersion string `json:"podman_version,omitempty"`
	PostgresVersion string `json:"postgres_version,omitempty"`
}
type runner func(context.Context, []byte, ...string) ([]byte, int)

func ptr[T any](v T) *T { return &v }
func newEvidence() evidence {
	return evidence{Schema:schema, Status:"invalid_input", Findings:[]string{}}
}
func (e *evidence) finding(code string) {
	e.Status="findings"
	e.Findings=append(e.Findings,code)
}
func (o options) valid() bool {
	return (imagePattern.MatchString(o.image) || localImageID.MatchString(o.image)) && o.maxRTO > 0 && o.maxRTO <= 180000 && o.maxRPO >= 0 && o.maxRPO <= 86400
}
type limitedBuffer struct { buffer bytes.Buffer }
func (b *limitedBuffer) Write(p []byte) (int,error) {
	if len(p)>maxOutput-b.buffer.Len() { return 0, errors.New("output limit exceeded") }
	return b.buffer.Write(p)
}
func localRunner(binary string) runner {
	return func(ctx context.Context, input []byte, args ...string) ([]byte,int) {
		callCtx,cancel:=context.WithTimeout(ctx,45*time.Second)
		defer cancel()
		cmd:=exec.CommandContext(callCtx,binary,append([]string{"--remote=false"},args...)...)
		// Do not inherit environment selectors for remote Podman connections.
		for _,entry:=range os.Environ() {
			key,_,_:=strings.Cut(entry,"=")
			switch key {
			case "CONTAINER_HOST","CONTAINER_CONNECTION","DOCKER_HOST","PODMAN_CONNECTIONS_CONF","CONTAINER_SSHKEY":
				continue
			}
			cmd.Env=append(cmd.Env,entry)
		}
		cmd.Stdin=bytes.NewReader(input)
		var out limitedBuffer
		cmd.Stdout=&out
		cmd.Stderr=io.Discard
		if err:=cmd.Run();err!=nil {
			var exit *exec.ExitError
			if callCtx.Err()==nil && errors.As(err,&exit) { return nil,exit.ExitCode() }
			return nil,-1
		}
		return out.buffer.Bytes(),0
	}
}
func sql(ctx context.Context, r runner, name, query string) ([]byte,int) {
	return r(ctx,nil,"exec",name,"psql","-X","-q","-A","-t","-h","127.0.0.1","-U","postgres","-d","recovery","-v","ON_ERROR_STOP=1","-c",query)
}
func ready(ctx context.Context,r runner,name string) bool {
	wait,cancel:=context.WithTimeout(ctx,45*time.Second)
	defer cancel()
	for {
		probe,stop:=context.WithTimeout(wait,3*time.Second)
		out,code:=sql(probe,r,name,"SELECT 1")
		stop()
		if code==0 && strings.TrimSpace(string(out))=="1" { return true }
		select {
		case <-wait.Done(): return false
		case <-time.After(250*time.Millisecond):
		}
	}
}
func start(ctx context.Context,r runner,name,id,image string) bool {
	_,code:=r(ctx,nil,"run","--detach","--pull=never","--network=none","--name",name,
		"--label",labelKey+"="+id,"--security-opt=no-new-privileges","--pids-limit=128",
		"--memory=512m","--cpus=1","--read-only","--image-volume=ignore","--tmpfs","/var/lib/postgresql:rw,size=256m","--tmpfs","/var/run/postgresql:rw,size=16m",
		"--env","PGDATA=/var/lib/postgresql/data","--env","POSTGRES_DB=recovery",
		"--env","POSTGRES_HOST_AUTH_METHOD=trust",image)
	return code==0
}
func cleanup(r runner,names []string,id string) bool {
	ctx,cancel:=context.WithTimeout(context.Background(),60*time.Second)
	defer cancel()
	ok:=true
	for i:=len(names)-1;i>=0;i-- {
		name:=names[i]
		_,exists:=r(ctx,nil,"container","exists",name)
		if exists==1 { continue }
		if exists!=0 { ok=false; continue }
		label,code:=r(ctx,nil,"container","inspect","--format",`{{index .Config.Labels "io.recover-invariant.drill"}}`,name)
		if code!=0 || strings.TrimSpace(string(label))!=id { ok=false; continue }
		_,removed:=r(ctx,nil,"rm","--force","--volumes",name)
		_,after:=r(ctx,nil,"container","exists",name)
		if removed!=0 || after!=1 { ok=false }
	}
	return ok
}
func parseInt(data []byte) (int64,bool) {
	n,err:=strconv.ParseInt(strings.TrimSpace(string(data)),10,64)
	return n,err==nil && n>=0
}
func drill(ctx context.Context,r runner,o options,id string) (e evidence) {
	e=newEvidence()
	if !o.valid() || !regexp.MustCompile(`^[0-9a-f]{32}$`).MatchString(id) {
		e.Findings=append(e.Findings,"invalid_options")
		return
	}
	e.Image=o.image
	rootless,code:=r(ctx,nil,"info","--format","{{.Host.Security.Rootless}}")
	if code!=0 || strings.TrimSpace(string(rootless))!="true" {
		e.Findings=append(e.Findings,"rootless_runtime_required")
		return
	}
	if _,code=r(ctx,nil,"image","exists",o.image);code!=0 {
		e.Findings=append(e.Findings,"reviewed_local_image_required")
		return
	}
	if localImageID.MatchString(o.image) {
		format := `{{.Id}} {{index .Config.Labels "io.recover-invariant.r07.variant"}}`
		details, code := r(ctx, nil, "image", "inspect", "--format", format, o.image)
		fields := strings.Fields(string(details))
		if code != 0 || len(fields) != 2 || strings.TrimPrefix(fields[0], "sha256:") != o.image || fields[1] != imageVariant {
			e.Findings = append(e.Findings, "reviewed_local_image_required")
			return
		}
	}
	version,code:=r(ctx,nil,"--version")
	if code!=0 || !regexp.MustCompile(`^podman version [0-9][0-9A-Za-z.+-]*$`).MatchString(strings.TrimSpace(string(version))) {
		e.Findings=append(e.Findings,"runtime_version_unavailable")
		return
	}
	e.PodmanVersion=strings.TrimSpace(string(version))
	source:="recover-invariant-"+id+"-source"
	target:="recover-invariant-"+id+"-target"
	names:=[]string{}
	defer func(){
		if len(names)>0 {
			e.CleanupVerified=ptr(cleanup(r,names,id))
			if !*e.CleanupVerified { e.finding("cleanup_not_verified") }
		}
		switch ctx.Err() {
		case context.Canceled:
			e.finding("interrupted")
		case context.DeadlineExceeded:
			e.finding("deadline_exceeded")
		}
	}()
	for _,name:=range []string{source,target} {
		if _,code=r(ctx,nil,"container","exists",name);code!=1 {
			e.finding("container_name_not_available")
			return
		}
	}
	names=append(names,source)
	if !start(ctx,r,source,id,o.image) || !ready(ctx,r,source) { e.finding("source_start_failed"); return }
	pg,code:=sql(ctx,r,source,"SHOW server_version_num")
	if code!=0 || !regexp.MustCompile(`^[0-9]{5,6}$`).MatchString(strings.TrimSpace(string(pg))) {
		e.finding("postgres_version_unavailable");return
	}
	e.PostgresVersion=strings.TrimSpace(string(pg))
	if _,code=sql(ctx,r,source,seedSQL);code!=0 { e.finding("seed_failed"); return }
	archive,code:=r(ctx,nil,"exec",source,"pg_dump","-h","127.0.0.1","-U","postgres","-d","recovery","--format=custom","--no-owner","--no-privileges")
	if code!=0 || len(archive)==0 || len(archive)>maxOutput { e.finding("backup_failed"); return }
	if _,code=sql(ctx,r,source,laterSQL);code!=0 { e.finding("source_advance_failed");return }
	raw,code:=sql(ctx,r,source,watermarkSQL)
	watermark,valid:=parseInt(raw)
	if code!=0 || !valid || watermark!=180 { e.finding("source_watermark_invalid"); return }
	e.SourceWatermark=ptr(watermark)
	if o.corrupt { archive=[]byte("synthetic invalid archive") }
	digest:=sha256.Sum256(archive)
	e.ArchiveSHA256=hex.EncodeToString(digest[:])
	begin:=time.Now()
	names=append(names,target)
	if !start(ctx,r,target,id,o.image) || !ready(ctx,r,target) { e.finding("target_start_failed");return }
	_,code=r(ctx,archive,"exec","-i",target,"pg_restore","-h","127.0.0.1","-U","postgres","-d","recovery","--exit-on-error","--single-transaction","--no-owner","--no-privileges")
	if code!=0 { e.finding("restore_failed"); return }
	raw,code=sql(ctx,r,target,rowsSQL)
	e.RowsMatch=ptr(code==0 && strings.TrimSpace(string(raw))=="1|100|alpha\n2|120|beta")
	raw,code=sql(ctx,r,target,healthSQL)
	e.HealthOK=ptr(code==0 && strings.TrimSpace(string(raw))=="1")
	raw,code=sql(ctx,r,target,watermarkSQL)
	restored,valid:=parseInt(raw)
	if code!=0 || !valid || restored>watermark { e.finding("restored_watermark_invalid");return }
	e.RestoredWatermark=ptr(restored)
	gap:=watermark-restored
	e.DataGap=ptr(gap)
	if !*e.RowsMatch { e.finding("row_invariants_failed") }
	if !*e.HealthOK { e.finding("health_check_failed") }
	if *e.RowsMatch && *e.HealthOK {
		elapsed:=time.Since(begin).Milliseconds()
		e.RTOms=ptr(elapsed)
		if elapsed>o.maxRTO { e.finding("rto_budget_exceeded") }
	}
	if gap>o.maxRPO { e.finding("synthetic_rpo_budget_exceeded") }
	if len(e.Findings)==0 { e.Status="ok" }
	return
}
func main() {
	f:=flag.NewFlagSet("recover-drill",flag.ContinueOnError)
	f.SetOutput(io.Discard)
	var o options
	f.StringVar(&o.image,"image","","reviewed local image ID or official PostgreSQL digest")
	f.Int64Var(&o.maxRTO,"max-rto-ms",120000,"synthetic recovery duration budget")
	f.Int64Var(&o.maxRPO,"max-rpo-s",60,"synthetic data gap budget")
	f.BoolVar(&o.corrupt,"corrupt-archive",false,"synthetic negative restore case")
	e:=newEvidence()
	if f.Parse(os.Args[1:])!=nil || f.NArg()!=0 || !o.valid() {
		e.Findings=append(e.Findings,"invalid_options")
	} else if runtime.GOOS!="linux" || os.Geteuid()<=0 {
		e.Findings=append(e.Findings,"unprivileged_linux_required")
	} else if binary,err:=exec.LookPath("podman");err!=nil {
		e.Findings=append(e.Findings,"podman_not_available")
	} else {
		var id [16]byte
		if _,err:=rand.Read(id[:]);err!=nil {
			e.Findings=append(e.Findings,"random_identifier_unavailable")
		} else {
			ctx,stop:=signal.NotifyContext(context.Background(),os.Interrupt,syscall.SIGTERM)
			ctx,cancel:=context.WithTimeout(ctx,180*time.Second)
			e=drill(ctx,localRunner(binary),o,hex.EncodeToString(id[:]))
			cancel()
			stop()
		}
	}
	if err:=json.NewEncoder(os.Stdout).Encode(e);err!=nil { fmt.Fprintln(os.Stderr,"evidence output failed");os.Exit(2) }
	switch e.Status { case "ok": os.Exit(0); case "findings": os.Exit(1); default: os.Exit(2) }
}
