# CIA-3B: End-to-End DevOps Mini Project

**Assignment:** Build an end-to-end DevOps mini project that ties together CI/CD, Kubernetes and monitoring.

**Stack:** Docker · Kubernetes (minikube or kind) · Helm · GitHub Actions · Jenkins · Prometheus · Grafana

---

## Part A: The big picture

### What you are building

A small **Unit Converter** web app (already written for you in `app/`) moves through a full delivery pipeline:

```
  you push code
       │
       ▼
┌──────────────────┐   image:<sha>   ┌──────────────┐
│ GitHub Actions   │ ──────────────▶ │  GHCR        │
│ (CI: test, build,│                 │ (registry)   │
│  push, helm lint)│                 └──────┬───────┘
└──────────────────┘                        │ pull
       │ (new commit seen)                  │
       ▼                                    ▼
┌──────────────────┐  helm upgrade  ┌────────────────────────────┐
│ Jenkins          │ ─────────────▶ │ Kubernetes cluster         │
│ (CD: deploy to   │                │  ├─ unit-converter (Helm)  │
│  the cluster,    │                │  │   Deployment/Service    │
│  smoke test)     │                │  └─ monitoring namespace   │
└──────────────────┘                │      Prometheus ──scrapes─▶ /metrics
                                    │      Grafana  ◀── queries  │
                                    │      Alertmanager          │
                                    └────────────────────────────┘
```

### Who does what

| Tool | Job in this project |
|---|---|
| **Docker** | Package the app into an image that runs the same way everywhere |
| **GitHub Actions** | **CI**: on every push, run the tests, build the image, push it to GHCR, lint the Helm chart |
| **Jenkins** | **CD**: deploy the image GitHub Actions built to *your* cluster with Helm, then smoke-test it |
| **Kubernetes** | Run the app: replicas, self-healing, rolling updates, health probes |
| **Helm** | Template and version the Kubernetes manifests so one command installs or upgrades the app |
| **Prometheus** | Scrape `/metrics` from every app pod, store the time series, evaluate alert rules |
| **Grafana** | Dashboards on top of Prometheus |

> **Why split CI and CD between two tools?** GitHub's runners cannot reach a cluster on your laptop, but a local Jenkins can. This split is also how many real teams work: a hosted CI builds the artifact, and a deployer inside the network ships it. Put this reasoning in your report.

### The app (already done)

`app/app.py` is a Flask app that converts length, weight, volume and temperature.

| Endpoint | Purpose |
|---|---|
| `GET /` | Small HTML UI |
| `GET /api/units` | Lists the categories and their units |
| `GET /api/convert?category=length&value=5&from=km&to=mi` | Does a conversion |
| `GET /healthz` | Health check; returns the `APP_VERSION` env var |
| `GET /metrics` | Prometheus metrics: `http_requests_total`, `http_request_duration_seconds`, `conversions_total{category}` |

It also has `test_app.py` (pytest) and a `Dockerfile` (gunicorn, runs as non-root).

### Final repo layout to aim for

```
cia3b/
├── app/                 # done
├── helm/unit-converter/ # you write (Phase 4)
├── k8s/                 # you write (Phase 3); raw manifests, later replaced by Helm
├── monitoring/          # you write (Phase 5): values, dashboard JSON, alert rules
├── Jenkinsfile          # you write (Phase 7)
└── instructions.md
.github/workflows/cia3b-ci.yml   # you write (Phase 6); must sit at the repo root
```

### What "done" looks like

1. A push to the `cia-3b` branch turns the GitHub Actions run green and puts a new image in GHCR, tagged with the commit SHA.
2. Jenkins picks up the commit, runs `helm upgrade`, and the pods roll over to the new version with no downtime.
3. `/healthz` on the cluster reports the new version.
4. A Grafana dashboard shows request rate, latency and conversions by category for the app.
5. A Prometheus alert fires when you deliberately break something.

---

## Part B: Step-by-step

Each phase gives you a **Goal**, **Tasks**, **Hints** (things to look up, not answers), and a **Checkpoint** that proves the phase works. Don't start the next phase until the checkpoint passes. Take a screenshot at each checkpoint for your report.

### Phase 0: Prerequisites

**Goal:** All the tools are installed and a local cluster is running.

**Tasks**
- Check that `docker`, `kubectl`, `helm`, `minikube` (or `kind`) and `git` all work.
- Start a cluster with at least 2 CPUs and 4 GB of RAM, since the monitoring stack is heavy.
- Get Jenkins running. Either a local install or the `jenkins/jenkins:lts` container works, but think now about how Jenkins will reach your cluster (see Phase 7).

**Hints:** `minikube start --help` (look at the cpus and memory flags). `kubectl get nodes`.

**Checkpoint:** `kubectl get nodes` shows a node in the `Ready` state.

---

### Phase 1: Understand and run the app locally

**Goal:** Know what you're shipping before you ship it.

**Tasks**
- Create a virtualenv, install `app/requirements.txt`, run the tests, then run the app.
- Call each endpoint with `curl`. Do a few conversions, then look at `/metrics` and find your conversions there.
- Read `app.py`. Be able to explain what `before_request` and `after_request` do for the metrics.

**Checkpoint:** `pytest` passes. `curl localhost:8000/metrics | grep conversions_total` shows counts.

**Think about:** Why does the Dockerfile run gunicorn with **one** worker and threads, and not several workers? (Hint: where do Prometheus counters live in memory?)

---

### Phase 2: Containerize

**Goal:** The app runs as a container.

**Tasks**
- Build the image from `app/`, run it, and map a port.
- Pass `APP_VERSION` as an environment variable and check that `/healthz` reports it.
- Optional: add a `.dockerignore` and check how big the image is.

**Hints:** `docker build -t`, `docker run -p -e`, `docker images`.

**Checkpoint:** `curl localhost:<port>/healthz` returns your version string from inside the container.

---

### Phase 3: Kubernetes with raw manifests

**Goal:** Write each Kubernetes object by hand once, so you know what Helm will generate for you later.

**Tasks**
- Get the image into the cluster. For now, load the local image straight into minikube or kind. You'll switch to GHCR later.
- In `cia3b/k8s/`, write:
  - a **Namespace** for the app,
  - a **Deployment** with 2 replicas, a container port of 8000, the `APP_VERSION` env var, CPU/memory **requests and limits**, and **readiness and liveness probes** that hit `/healthz`,
  - a **Service** that exposes port 80 and targets port 8000. Give the port a **name** (e.g. `http`), because Prometheus will need it.
- Apply the manifests, then reach the app through the Service.
- Experiment: delete a pod and watch it come back. Change the env var, re-apply, and watch the rolling update.

**Hints:** `minikube image load` / `kind load docker-image`, `imagePullPolicy`, `kubectl apply -f`, `kubectl port-forward svc/...`, `kubectl rollout status`, `kubectl describe pod` (your best friend when something breaks).

**Checkpoint:** `kubectl get pods` shows 2/2 Running, and `curl` through a port-forward returns a conversion.

---

### Phase 4: Package it as a Helm chart

**Goal:** One command installs or upgrades the app, and every setting that changes between environments lives in `values.yaml`.

**Tasks**
- Scaffold a chart in `cia3b/helm/unit-converter`, then **delete what you don't need** from the scaffold.
- Move your Phase 3 manifests into `templates/` and replace hard-coded values with template values: image repository and tag, replica count, resources, app version, and service port.
- Add a `ServiceMonitor` template that only renders when a value such as `serviceMonitor.enabled` is true. You'll need it in Phase 5.
- Remove the raw manifests from the cluster, then install the chart.
- Practise `helm upgrade` with `--set image.tag=...`, `helm history`, and `helm rollback`.

**Hints:** `helm create`, `helm lint`, `helm template` (renders the templates locally so you can see what Helm would apply), `{{ .Values.x }}`, `{{- if }}`, `helm upgrade --install`.

**Checkpoint:** `helm upgrade --install` gives the same working app as Phase 3. `helm rollback` takes you back to an earlier revision.

---

### Phase 5: Monitoring with Prometheus and Grafana

**Goal:** Prometheus finds and scrapes your pods by itself, and Grafana shows them.

**Tasks**
- Install the **kube-prometheus-stack** Helm chart (prometheus-community repo) into a `monitoring` namespace. Keep any overrides in `cia3b/monitoring/values.yaml`.
- Find out which **label** the Prometheus operator looks for on `ServiceMonitor` objects. Then either add that label to your ServiceMonitor or change the operator's selector setting. This is the most common place students get stuck.
- Enable the ServiceMonitor in your chart and upgrade.
- Confirm that Prometheus shows your app as a target in the **UP** state.
- Build a Grafana dashboard with at least these panels:
  - request rate per endpoint,
  - error rate (non-2xx responses),
  - p95 latency,
  - conversions per category,
  - number of running pods.
- Export the dashboard JSON to `cia3b/monitoring/`. Stretch goal: ship it as a ConfigMap labelled so the Grafana sidecar loads it automatically.
- Write a `PrometheusRule` with at least one alert, for example "error rate above X% for 1 minute" or "fewer than 2 pods are up".

**Hints:** `rate()`, `sum by (...)`, `histogram_quantile(0.95, sum by (le) (rate(..._bucket[5m])))`, `kube_deployment_status_replicas_available`. The Grafana admin password is in a Secret created by the chart. Port-forward to reach the Prometheus, Grafana and Alertmanager UIs.

**Checkpoint:** Generate some traffic with a `curl` loop. The dashboard panels move, and Prometheus → Alerts lists your rule.

---

### Phase 6: CI with GitHub Actions

**Goal:** Every push is tested, built and published automatically.

**Tasks**
- Create `.github/workflows/cia3b-ci.yml` at the **repo root**. Look at the existing `lab07-ci-cd.yml` for the general shape.
- Trigger it on pushes to `cia-3b` that touch `cia3b/**`, and also allow manual runs.
- Job 1, **test**: set up Python, install the dependencies, run pytest.
- Job 2, **build and push**: depends on test. Log in to GHCR, then build and push the image tagged with **both** the commit SHA and `latest`.
- Job 3, **helm lint**: run `helm lint` (and optionally `helm template`) on the chart, so a broken chart fails CI before Jenkins ever tries to deploy it.
- Optional: an image vulnerability scan (Trivy) and Docker layer caching.
- Make the GHCR package readable by your cluster. Either make it public, or create an `imagePullSecret` and wire it into the chart.

**Hints:** `needs:`, `permissions: packages: write`, `docker/login-action`, `docker/build-push-action`, `${{ github.sha }}`, `azure/setup-helm`. GHCR image names must be lowercase.

**Checkpoint:** A push produces a green run, and the image `ghcr.io/<you>/.../unit-converter:<sha>` appears under your GitHub Packages.

---

### Phase 7: CD with Jenkins

**Goal:** Jenkins deploys each new commit to the cluster.

**Tasks**
- Give Jenkins what it needs: `kubectl`, `helm`, and a **kubeconfig stored as a Jenkins credential** (a secret file). Don't bake the kubeconfig into the image or commit it.
- Solve the networking. A Jenkins *container* can't use `127.0.0.1` to reach a minikube API server, so work out how the two can talk. Options include a shared Docker network, `--network host`, or running Jenkins natively. Document the option you chose and why.
- Write `cia3b/Jenkinsfile`, a declarative pipeline with these stages:
  1. **Checkout** the repo.
  2. **Resolve the image tag** from the commit SHA, which must match the tag GitHub Actions pushed.
  3. **Wait for the image**: make sure the image for this SHA exists in GHCR before deploying, because Jenkins may see the commit before CI has finished.
  4. **Deploy**: `helm upgrade --install` with the new tag and `APP_VERSION`, using `--wait` and a timeout.
  5. **Smoke test**: call `/healthz` inside the cluster and fail the build if the version doesn't match.
  6. **post { failure }**: roll back with Helm.
- Create a Pipeline job that reads the Jenkinsfile from SCM, points at your repo and the `cia-3b` branch, and triggers by **polling SCM**. (A webhook needs a public URL, which is a stretch goal.)

**Hints:** `withCredentials([file(...)])`, `environment { }`, `sh 'git rev-parse HEAD'`, `docker manifest inspect` or `skopeo inspect` to check whether an image exists, `kubectl run --rm -i --restart=Never curlimages/curl ...` for an in-cluster curl, `helm rollback`.

**Checkpoint:** Jenkins runs the pipeline green, `helm history` shows a new revision, and the pods carry the new tag.

---

### Phase 8: End-to-end demo (this is what you present)

Do the whole loop live and record it.

1. Change something visible, such as adding a unit (`"yd": 0.9144`) and a test for it, and bump the version.
2. `git push` to `cia-3b`.
3. Show GitHub Actions going green and the new tag appearing in GHCR.
4. Show Jenkins picking up the commit and deploying.
5. Show `kubectl rollout status` and `/healthz` reporting the new version, and the new unit in the UI.
6. Show Grafana: traffic continued during the rollout, and the pod count changed.
7. **Break it on purpose.** Push a commit whose tests fail and show that CI stops it, so nothing gets deployed. Then make the app return errors or scale it to 1 replica, and show your alert going from *pending* to *firing*.

---

### Phase 9: Report checklist

- [ ] Architecture diagram (redraw the one in Part A, adjusted to your setup)
- [ ] Why GitHub Actions for CI and Jenkins for CD
- [ ] Screenshots from every checkpoint
- [ ] Your Helm `values.yaml` with each value explained
- [ ] PromQL queries used in each dashboard panel, plus the alert rule, with explanations
- [ ] Problems you hit and how you fixed them (examiners like this section)
- [ ] Possible improvements: GitOps (Argo CD), HPA autoscaling, Ingress with TLS, staging and prod environments through separate values files, image signing

---

## Common traps

| Symptom | Where to look |
|---|---|
| `ImagePullBackOff` | Image name/tag typo, GHCR package is private with no pull secret, or `imagePullPolicy` combined with a locally loaded image |
| Pod `Running` but `0/1 READY` | Readiness probe path or port is wrong; run `kubectl describe pod` |
| Prometheus target missing | The ServiceMonitor label doesn't match the operator's selector, the Service port isn't named, or the ServiceMonitor is in the wrong namespace |
| Metrics jump around between scrapes | More than one gunicorn worker per pod (see the Phase 1 question) |
| Jenkins `connection refused` to the cluster | The server URL in the kubeconfig points at `127.0.0.1` from inside a container |
| Jenkins deploys before the image exists | Phase 7 step 3 is missing or broken |
| `helm upgrade` hangs | `--wait` is waiting on pods that never become ready; check the pods, not Helm |
