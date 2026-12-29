"""R02. Synthetic workloads exclusively inside a fresh, single-node hosted runner cluster."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import secrets
import subprocess
import tempfile
import time

NODE = "kindest/node:v1.35.8@sha256:07b2536e30b803ed61d1677a79df6115f798ce64c80f9e22f6ed45afd09323c0"
SERVER = "velero/velero:v1.19.0@sha256:da94e0de154f837db0ada37ea0c168428943dab2c872efc10481189925de395f"
PLUGIN = "velero/velero-plugin-for-aws:v1.15.0@sha256:cb8fdbefc54e2d99b124f6611bc8cad31a1e546689dfb2a32c9307339c492750"
STORE = "adobe/s3mock:5.2.3@sha256:ab01a6946750f451ca215a47e91030695b260e4003b8a5a6201d25029b8fca92"
APP = "busybox:1.38.0-musl@sha256:d08c8fa1bd2ff48a2e28bab531d5076edf66eed42730a526557206210ebe529c"
CONFIG = "region=us-east-1,s3ForcePathStyle=true,s3Url=http://mock.velero.svc.cluster.local:9090"
RBAC = "rbac.authorization.k8s.io"
READ = ["get", "list", "watch"]
WRITE = READ + ["create", "patch", "update", "delete"]


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def evidence(**fields):
    print(json.dumps(dict(timestamp=int(time.time()), **fields)), flush=True)


def rows(count):
    return "".join(f"{i},{i * 60},event-{i:03d}\n" for i in range(1, count + 1)).encode()


def recovered(before, after, restored):
    require(before == rows(100) and after == rows(101), "source mismatch")
    require(restored == before and restored != after, "restored rows differ from backup")
    latest = int(restored.splitlines()[-1].split(b",")[1])
    live = int(after.splitlines()[-1].split(b",")[1])
    return dict(sha256=hashlib.sha256(restored).hexdigest(), rows=100, latest_utc=latest,
                source_latest_utc=live, gap_seconds=live - latest)


def isolated(env):
    return (env.get("GITHUB_REPOSITORY") == "Parsa-Emami/recover-invariant"
            and env.get("GITHUB_EVENT_NAME") == "pull_request"
            and env.get("RUNNER_ENVIRONMENT") == "github-hosted"
            and env.get("GITHUB_ACTIONS") == "true")


def resource(kind, name, namespace="", api="v1", **fields):
    meta = {"name": name}
    if namespace:
        meta["namespace"] = namespace
    return dict(apiVersion=api, kind=kind, metadata=meta, **fields)


def rights(namespace, rules):
    kind = "Role" if namespace else "ClusterRole"
    api = RBAC + "/v1"
    policy = [dict(apiGroups=[group], resources=resources.split(), verbs=verbs)
              for group, resources, verbs in rules]
    return [resource(kind, "r02", namespace, api, rules=policy),
            resource(kind + "Binding", "r02", namespace, api,
                     roleRef=dict(apiGroup=RBAC, kind=kind, name="r02"),
                     subjects=[dict(kind="ServiceAccount", name="r02", namespace="velero")])]


def metadata_rights():
    # Velero initializes its service-account action even for PVC-only backups.
    return rights("", [
        ("", "pods nodes namespaces persistentvolumes persistentvolumeclaims configmaps", READ),
        ("apps", "deployments daemonsets replicasets statefulsets", READ),
        (RBAC, "clusterrolebindings", ["list"]),
        ("storage.k8s.io", "storageclasses csidrivers", READ),
        ("apiextensions.k8s.io", "customresourcedefinitions", READ),
    ])


def installer():
    return ["velero", "install", "--dry-run", "-o", "json", "--provider", "aws",
            "--bucket", "r02-local", "--plugins", PLUGIN, "--image", SERVER, "--no-secret",
            "--use-node-agent", "--use-volume-snapshots=false", "--pod-volume-operation-timeout=3m",
            "--service-account-name=r02", "--backup-location-config", CONFIG]


def workloads(manifest):
    services = []
    for item in manifest["items"]:
        kind = item["kind"]
        if kind in ("Namespace", "CustomResourceDefinition"):
            continue
        require(kind in ("BackupStorageLocation", "Deployment", "DaemonSet"), "unexpected installer object")
        if kind != "BackupStorageLocation":
            spec = item["spec"]["template"]["spec"]
            if kind == "Deployment":
                # Bound shutdown to the same one-second grace used in the interruption trial.
                spec["terminationGracePeriodSeconds"] = 1
            require(spec["serviceAccountName"] == "r02", "unexpected identity")
            for plugin in spec.get("initContainers", []):
                require(plugin["image"] == PLUGIN, "unexpected plugin")
                plugin["name"] = "aws-plugin"
            for container in spec["containers"]:
                require(container["image"] == SERVER, "unexpected server")
                # S3Mock ignores the two literal SDK placeholders. No cloud identity exists.
                values = {"AWS_ACCESS_KEY_ID": "fixture", "AWS_SECRET_ACCESS_KEY": "fixture",
                          "AWS_EC2_METADATA_DISABLED": "true", "AWS_REGION": "us-east-1"}
                container.setdefault("env", []).extend(dict(name=k, value=v) for k, v in values.items())
        services.append(item)
    require(len(services) == 3, "incomplete installer output")
    return services


def app(namespace):
    pod = resource("Pod", "reader", namespace, spec={
        "automountServiceAccountToken": False,
        "securityContext": {"fsGroup": 1000, "runAsUser": 1000, "runAsNonRoot": True},
        "volumes": [{"name": "events", "persistentVolumeClaim": {"claimName": "events"}}],
        "containers": [{"name": "app", "image": APP, "command": ["sleep", "3600"],
                        "securityContext": {"allowPrivilegeEscalation": False, "capabilities": {"drop": ["ALL"]}},
                        "volumeMounts": [{"name": "events", "mountPath": "/data"}],
                        "readinessProbe": {"exec": {"command": ["test", "-s", "/data/rows.csv"]},
                                           "periodSeconds": 2}}],
    })
    pod["metadata"]["annotations"] = {"backup.velero.io/backup-volumes": "events"}
    return pod


class Trial:
    def __init__(self, home, tools):
        self.cluster = "r02-" + secrets.token_hex(6)
        self.node = self.cluster + "-control-plane"
        self.kube = str(home / "config")
        self.env = {"HOME": str(home), "KUBECONFIG": self.kube, "PATH": f"{tools}:/usr/bin:/bin",
                    "DOCKER_HOST": "unix:///var/run/docker.sock"}

    def run(self, *cmd, data=None, timeout=180):
        start = time.time()
        result = subprocess.run(cmd, env=self.env, capture_output=True, input=data, timeout=timeout)
        if cmd[1] != "get" or result.returncode:
            evidence(command=cmd, exit=result.returncode, start_utc=int(start))
        if result.returncode:
            raise RuntimeError(result.stderr.decode(errors="replace")[:600])
        return result.stdout

    def k(self, *options, **kwargs):
        return self.run("kubectl", *options, **kwargs)

    def create(self, *objects):
        self.k("create", "-f", "-", data=json.dumps(dict(apiVersion="v1", kind="List", items=objects)).encode())

    def get(self, resource, namespace="velero"):
        return json.loads(self.k("get", resource, "-n", namespace, "-o", "json"))

    def phase(self, obj, expected, timeout=210):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            status = self.get(obj).get("status", {})
            current = status.get("phase", "")
            if current in expected:
                evidence(object=obj, phase=current)
                return status
            if current in {"Completed", "PartiallyFailed", "Failed", "FailedValidation"}:
                raise RuntimeError(f"{obj}: unexpected {current}, {status.get('validationErrors', [])}")
            time.sleep(2)
        raise RuntimeError(f"{obj}: timed out waiting for {expected}, last phase {current!r}")

    def setup(self):
        config = json.loads(self.k("config", "view", "-o", "json"))
        require(config["current-context"] == "kind-" + self.cluster and len(config["clusters"]) == 1
                and re.fullmatch(r"https://127\.0\.0\.1:\d+", config["clusters"][0]["cluster"]["server"]),
                "expected a private loopback cluster")
        require(self.k("get", "nodes", "-o", "name").decode().splitlines() == ["node/" + self.node],
                "unexpected node")
        self.verified = True
        self.create(resource("Namespace", "velero"))
        self.create(resource("ServiceAccount", "r02", "velero"),
                    *metadata_rights(),
                    *rights("velero", [("velero.io", "*", WRITE),
                                       ("", "secrets configmaps pods pods/log events", WRITE),
                                       ("batch", "jobs", WRITE), ("coordination.k8s.io", "leases", WRITE)]))
        mock = resource("Pod", "mock", "velero", spec={
            "automountServiceAccountToken": False, "containers": [
                {"name": "s3mock", "image": STORE, "env": [
                    {"name": "COM_ADOBE_TESTING_S3MOCK_STORE_INITIAL_BUCKETS", "value": "r02-local"},
                    {"name": "JAVA_TOOL_OPTIONS", "value": "-Xmx512m"}],
                 "readinessProbe": {"tcpSocket": {"port": 9090}, "periodSeconds": 2}}]})
        mock["metadata"]["labels"] = {"app": "mock"}
        self.create(mock, resource("Service", "mock", "velero",
                                   spec={"selector": {"app": "mock"}, "ports": [{"port": 9090}]}))
        manifest = json.loads(self.run(*installer()))
        services = workloads(manifest)
        self.create(*(o for o in manifest["items"] if o["kind"] == "CustomResourceDefinition"))
        self.k("wait", "--for=condition=Established", "crd", "--all", "--timeout=90s")
        self.k("wait", "-n", "velero", "--for=condition=Ready", "pod/mock", "--timeout=140s")
        self.create(*services)
        for name in ("deployment/velero", "daemonset/node-agent"):
            self.k("rollout", "status", "-n", "velero", name, "--timeout=160s")
        self.phase("backupstoragelocation/default", {"Available"}, 120)

    def space(self, name, volume=False):
        self.create(resource("Namespace", name))
        self.create(*rights(name, [("", "pods persistentvolumeclaims", WRITE)]))
        if volume:
            path = "/var/local/" + name
            self.run("docker", "exec", self.node, "install", "-d", "-o", "1000", "-g", "1000", path)
            self.create(resource("PersistentVolume", name, spec={
                "capacity": {"storage": "64Mi"}, "accessModes": ["ReadWriteOnce"],
                "storageClassName": "", "local": {"path": path},
                "claimRef": {"namespace": name, "name": "events"},
                "nodeAffinity": {"required": {"nodeSelectorTerms": [{"matchExpressions": [
                    {"key": "kubernetes.io/hostname", "operator": "In", "values": [self.node]}]}]}},
            }))

    def volume_proof(self, operation, name):
        items = self.get("podvolume" + operation + "s")["items"]
        matches = [item for item in items if item["metadata"].get("labels", {}).get(
            "velero.io/" + operation + "-name") == name]
        require(len(matches) == 1 and matches[0]["status"]["phase"] == "Completed",
                f"{name}: missing completed volume {operation}")

    def read(self, namespace):
        self.k("wait", "pod/reader", "-n", namespace, "--for=condition=Ready", "--timeout=90s")
        return self.k("exec", "-n", namespace, "reader", "-c", "app", "--", "cat", "/data/rows.csv")

    def restore(self, name, source, backup):
        self.create(resource("Restore", name, "velero", "velero.io/v1",
                             spec=dict(backupName=backup, namespaceMapping={source: name})))

    def server_pods(self):
        return [pod["metadata"]["name"] for pod in self.get("pods")["items"]
                if pod["metadata"].get("labels", {}).get("deploy") == "velero"]

    def interrupt(self, namespace):
        pending = "restore/" + namespace
        self.phase(pending, {"InProgress"})
        for name in ("pvc/events", "pod/reader"):
            self.k("wait", "-n", namespace, "--for=create", name, "--timeout=60s")
            self.k("wait", "-n", namespace, "--for=jsonpath={.status.phase}=Pending", name, "--timeout=60s")
        old, = self.server_pods()
        self.phase(pending, {"InProgress"})

        # A direct pod deletion lets the Deployment start a replacement while the
        # original controller still owns work. Require a real zero-server interval.
        self.k("scale", "-n", "velero", "deployment/velero", "--current-replicas=1", "--replicas=0")
        self.k("wait", "-n", "velero", "--for=delete", "pod/" + old, "--timeout=60s")
        require(not self.server_pods(), "server overlap during interruption")
        evidence(interruption=namespace, stopped=True, phase=self.get(pending)["status"]["phase"])
        self.k("scale", "-n", "velero", "deployment/velero", "--current-replicas=0", "--replicas=1")
        self.k("rollout", "status", "-n", "velero", "deployment/velero", "--timeout=120s")
        new, = self.server_pods()
        require(new != old, "original controller survived")
        self.phase(pending, {"Failed", "PartiallyFailed"})
        require(self.get("pvc/events", namespace)["status"]["phase"] == "Pending", "unexpected binding")

    def run_cases(self, trial):
        start = int(time.time())
        source = f"source-{trial}"
        target = f"target-{trial}"
        missing = f"missing-{trial}"
        interrupted = f"interrupted-{trial}"
        self.space(source, True)
        self.space(target, True)
        self.space(missing)
        self.space(interrupted)
        claim = resource("PersistentVolumeClaim", "events", source, spec={
            "storageClassName": "", "accessModes": ["ReadWriteOnce"], "resources": {"requests": {"storage": "64Mi"}}})
        self.create(claim, app(source))
        self.k("wait", "-n", source, "pod/reader", "--for=jsonpath={.status.phase}=Running", "--timeout=90s")
        write = ["exec", "-i", "-n", source, "reader", "-c", "app", "--", "sh", "-c"]
        self.k(*write, "cat > /data/rows.csv", data=rows(100))
        before = self.read(source)
        require(before == rows(100), "unexpected fixture")
        self.create(resource("Backup", source, "velero", "velero.io/v1",
                             spec=dict(includedNamespaces=[source], snapshotVolumes=False,
                                       includedResources=["pods", "persistentvolumeclaims", "persistentvolumes"])))
        self.phase("backup/" + source, {"Completed"})
        self.volume_proof("backup", source)
        self.k(*write, "cat >> /data/rows.csv", data=rows(101)[len(before):])
        after = self.read(source)
        require(after == rows(101), "append failed")
        self.restore(missing, source, missing)
        validation = self.phase("restore/" + missing, {"FailedValidation"})
        require(missing in str(validation.get("validationErrors", [])), "missing backup not identified")
        require(not self.get("pods", missing)["items"], "unexpected missing-backup workload")

        # Withhold the target PV so the active restore stalls on the destination claim.
        self.restore(interrupted, source, source)
        self.interrupt(interrupted)
        self.phase("backupstoragelocation/default", {"Available"}, 120)
        then = time.monotonic()
        self.restore(target, source, source)
        self.phase("restore/" + target, {"Completed"})
        self.volume_proof("restore", target)
        require(self.get("pvc/events", target)["spec"]["volumeName"] == target, "wrong target PV")
        restored = self.read(target)
        results = recovered(before, after, restored)
        require(self.read(source) == after, "source changed during restore")
        evidence(trial=trial, start_utc=start, restore_validation_seconds=round(time.monotonic() - then, 3),
                 target=target, ready=True, **results)

    def exercise(self):
        evidence(os=platform.platform(), cpu=os.cpu_count(), storage="kind local PV on runner disk",
                 images=[NODE, SERVER, PLUGIN, APP, STORE], config=CONFIG)
        require(not self.run("kind", "get", "clusters").strip(), "expected no existing kind clusters")
        try:
            self.run("kind", "create", "cluster", "--name", self.cluster, "--image", NODE,
                     "--kubeconfig", self.kube, "--wait", "150s", timeout=300)
            self.setup()
            for trial in range(1, 4):
                self.run_cases(trial)
        except Exception:
            # Do not expose the kubeconfig, Kubernetes objects or raw logs.
            if getattr(self, "verified", False):
                status = self.k("get", "pods", "-A", "--no-headers").decode()
                print(status[:2000], flush=True)
                logs = self.k("logs", "-n", "velero", "deployment/velero", "--tail=80").decode()
                for line in logs.splitlines():
                    if "level=error" in line or "forbidden:" in line:
                        print(line[:380], flush=True)
            raise
        finally:
            self.run("kind", "delete", "cluster", "--name", self.cluster, "--kubeconfig", self.kube)
            require(self.cluster not in self.run("kind", "get", "clusters").decode().splitlines(), "cluster survived")
            evidence(cleanup="confirmed", cluster=self.cluster)


def main():
    require(isolated(os.environ), "requires an isolated GitHub-hosted pull request runner")
    root = Path(os.environ["RUNNER_TEMP"])
    with tempfile.TemporaryDirectory(dir=root) as work:
        Trial(Path(work), root / "r02-bin").exercise()


if __name__ == "__main__":
    main()
