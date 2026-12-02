package main

import (
	"context"
	"io"
	"reflect"
	"strings"
	"testing"
)

const testID="0123456789abcdef0123456789abcdef"

func testOptions() options {
	return options{image:"docker.io/library/postgres@sha256:"+strings.Repeat("a",64),maxRTO:120000,maxRPO:60}
}
type fakePodman struct {
	names map[string]bool
	rootful bool
	failCleanup bool
	restored bool
	starts [][]string
	imageMetadata string
}
func (f *fakePodman) run(_ context.Context,input []byte,args ...string)([]byte,int) {
	switch args[0] {
	case "info": if f.rootful { return []byte("false"),0 };return []byte("true"),0
	case "image":
		if args[1] == "inspect" {
			return []byte(f.imageMetadata), 0
		}
		return nil,0
	case "--version": return []byte("podman version 5.0.0"),0
	case "container":
		switch args[1] {
		case "exists": if f.names[args[2]] { return nil,0 };return nil,1
		case "inspect": return []byte(testID),0
		}
	case "run":
		f.starts=append(f.starts,append([]string{},args...))
		for i,a:=range args { if a=="--name" { f.names[args[i+1]]=true } }
		return nil,0
	case "rm":
		if f.failCleanup { return nil,125 }
		delete(f.names,args[len(args)-1]);return nil,0
	case "exec":
		if args[1]=="-i" {
			if string(input)=="synthetic invalid archive" {return nil,1}
			f.restored=true
			return nil,0
		}
		if args[2]=="pg_dump" { return []byte("synthetic archive"),0 }
		query:=args[len(args)-1]
		switch query {
		case "SELECT 1",healthSQL: return []byte("1\n"),0
		case "SHOW server_version_num":return []byte("170005\n"),0
		case seedSQL,laterSQL:return nil,0
		case rowsSQL:return []byte("1|100|alpha\n2|120|beta\n"),0
		case watermarkSQL:
			if strings.HasSuffix(args[1],"-source") { return []byte("180\n"),0 }
			return []byte("120\n"),0
		}
	}
	return nil,125
}
func fresh() *fakePodman {return &fakePodman{names:map[string]bool{}}}
func TestSuccessAndIsolation(t *testing.T) {
	f:=fresh()
	e:=drill(context.Background(),f.run,testOptions(),testID)
	if e.Status!="ok" || e.DataGap==nil || *e.DataGap!=60 || e.RTOms==nil || e.CleanupVerified==nil || !*e.CleanupVerified || !f.restored || len(f.names)!=0 { t.Fatalf("unexpected evidence: %+v",e) }
	if len(f.starts)!=2 {t.Fatal("expected two isolated containers")}
	for _,args:=range f.starts {
		joined:=strings.Join(args," ")
		for _,want:=range []string{"--pull=never","--network=none","--security-opt=no-new-privileges","--pids-limit=128","--memory=512m","--read-only","--image-volume=ignore"} {if !strings.Contains(joined,want){t.Errorf("missing %s",want)}}
		for _,bad:=range []string{"--privileged","--publish","--volume","--mount","--network=host"} {if strings.Contains(joined,bad){t.Errorf("unsafe flag %s",bad)}}
	}
}
func TestCorruptedArchiveFailsAndCleans(t *testing.T) {
	f:=fresh();o:=testOptions();o.corrupt=true
	e:=drill(context.Background(),f.run,o,testID)
	if e.Status!="findings" || !reflect.DeepEqual(e.Findings,[]string{"restore_failed"}) || e.CleanupVerified==nil || !*e.CleanupVerified || e.RTOms!=nil || len(f.names)!=0 {t.Fatalf("unexpected evidence: %+v",e)}
}
func TestBudgetAndCleanupFailure(t *testing.T) {
	f:=fresh();f.failCleanup=true;o:=testOptions();o.maxRPO=0
	e:=drill(context.Background(),f.run,o,testID)
	if e.Status!="findings" || !reflect.DeepEqual(e.Findings,[]string{"synthetic_rpo_budget_exceeded","cleanup_not_verified"}) || e.CleanupVerified==nil || *e.CleanupVerified {t.Fatalf("unexpected evidence: %+v",e)}
}
func TestInvalidImageAndRootfulRuntime(t *testing.T) {
	f:=fresh();o:=testOptions();o.image="postgres:latest"
	e:=drill(context.Background(),f.run,o,testID)
	if e.Status!="invalid_input" || len(f.starts)!=0 {t.Fatal("mutable image accepted")}
	f.rootful=true
	e=drill(context.Background(),f.run,testOptions(),testID)
	if e.Status!="invalid_input" || len(f.starts)!=0 || e.CleanupVerified!=nil {t.Fatal("rootful runtime accepted")}
}

func TestLocalImageIdentityAndVariant(t *testing.T) {
	o := testOptions()
	o.image = strings.Repeat("a", 64)
	for _, metadata := range []string{
		"sha256:" + strings.Repeat("b", 64) + " " + imageVariant,
		"sha256:" + o.image + " unreviewed",
	} {
		f := fresh()
		f.imageMetadata = metadata
		e := drill(context.Background(), f.run, o, testID)
		if e.Status != "invalid_input" || !reflect.DeepEqual(e.Findings, []string{"reviewed_local_image_required"}) || len(f.starts) != 0 {
			t.Fatalf("accepted unmatched image metadata: %+v", e)
		}
	}
	f := fresh()
	f.imageMetadata = "sha256:" + o.image + " " + imageVariant
	if e := drill(context.Background(), f.run, o, testID); e.Status != "ok" {
		t.Fatalf("rejected exact local candidate: %+v", e)
	}
}

func TestBoundedOutputCannotBypassViaCopy(t *testing.T) {
	var buffer limitedBuffer
	_,err:=io.Copy(&buffer,strings.NewReader(strings.Repeat("x",maxOutput+1)))
	if err==nil || buffer.buffer.Len()>maxOutput {t.Fatal("oversized output accepted")}
}

func FuzzOptions(f *testing.F) {
	f.Add("docker.io/library/postgres@sha256:"+strings.Repeat("a",64),int64(120000),int64(60))
	f.Add("postgres:latest",int64(1),int64(0))
	f.Add("docker.io/library/postgres@sha256:"+strings.Repeat("0",64),int64(-1),int64(86401))
	f.Fuzz(func(t *testing.T,image string,rto,rpo int64){
		o:=options{image:image,maxRTO:rto,maxRPO:rpo}
		prefix:="docker.io/library/postgres@sha256:"
		digest := strings.TrimPrefix(image, prefix)
		valid := len(digest) == 64 && rto > 0 && rto <= 180000 && rpo >= 0 && rpo <= 86400
		if valid {
			for _, c := range digest {
				if !strings.ContainsRune("0123456789abcdef", c) {
					valid = false
					break
				}
			}
		}
		if o.valid()!=valid {t.Fatal("unexpected acceptance")}
	})
}
func FuzzParseInt(f *testing.F) {
	for _,s:=range []string{"0","180","-1","9223372036854775808","NaN"," 120\n"} {f.Add(s)}
	f.Fuzz(func(t *testing.T,s string){
		n,ok:=parseInt([]byte(s))
		if ok && n<0 {t.Fatal("accepted negative watermark")}
	})
}
