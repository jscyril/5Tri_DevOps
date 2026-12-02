Here's a full*/1*through for minikube. I used nginx because the paper says "the provided container image" without naming it. Swap in the real image wherever you see nginx:1.27.

---

Setup

minikube start            # starts a local single-node Kubernetes cluster
kubectl get nodes # checks the cluster is up (node should be "Ready")
mkdir cia3 && cd cia3 # one folder for all the YAML files you submit

---

Task 1: Deployment (4 marks)

deployment.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-app
  labels:
    app: web-app
spec:
  replicas: 2 # run 2 copies of the app
  selector:
    matchLabels:
      app: web-app            # Deployment manages pods with this label
  template:
    metadata:
      labels:
        app: web-app # must match the selector above
    spec:
      containers:
      - name: web
        image: nginx:1.27 # <-- the provided image goes here
        ports:
        - containerPort: 80

kubectl apply -f deployment.yaml # creates the Deployment, or updates it if it exists
kubectl get deployments # READY should show 2/2
kubectl rollout status deployment/web-app # waits until every pod is up
kubectl get pods -o wide # lists pods with status, IP and node
kubectl describe pod <pod-name> # full details plus Events (shows image pull, start)
kubectl logs <pod-name> # the app's stdout, which proves it is running

A Deployment keeps the requested number of pods running and recreates any that die. A bare Pod does not, so a Deployment gets you the full marks.

---

Task 2: Service (3 marks)

service.yaml
apiVersion: v1
kind: Service
metadata:
  name: web-app-svc
spec:
  type: NodePort # reachable from outside the cluster
  selector:
    app: web-app # sends traffic to pods with this label
  ports:
- port: 80 # Service port inside the cluster
    targetPort: 80            # container port
    nodePort: 30080 # port opened on the node (30000-32767)

kubectl apply -f service.yaml
kubectl get svc # shows the Service, its ClusterIP and NodePort
kubectl get endpoints web-app-svc # pod IPs behind the Service (empty means the selector is wrong)
minikube service web-app-svc --url        # prints a URL you can reach from your machine
curl $(minikube service web-app-svc --url) # should return the nginx welcome page

If minikube service doesn't work for you, use this instead:
kubectl port-forward svc/web-app-svc 8080:80 # tunnels localhost:8080 to the Service
curl localhost:8080

---

Task 3: ConfigMap (3 marks)

configmap.yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-config
data:
  APP_ENV: "production"
  APP_COLOR: "blue"
  APP_PORT: "80"

Task 4: Secret (3 marks)

secret.yaml
apiVersion: v1
kind: Secret
metadata:
  name: app-secret
type: Opaque
stringData: # plain text here; Kubernetes base64-encodes it on save
  DB_USER: "admin"
  DB_PASSWORD: "S3cureP@ss"

Inject both into the app

Add this under the container in deployment.yaml, at the same level as image::
        envFrom:
        - configMapRef:
            name: app-config # every ConfigMap key becomes an env variable
        - secretRef:
            name: app-secret # every Secret key becomes an env variable

kubectl apply -f configmap.yaml
kubectl apply -f secret.yaml
kubectl apply -f deployment.yaml # pod template changed, so pods are replaced (rolling update)
kubectl rollout status deployment/web-app

kubectl get configmap app-config -o yaml # shows the stored config
kubectl describe configmap app-config

kubectl get secret app-secret -o yaml # values are shown base64-encoded, not in plain text
kubectl get secret app-secret -o jsonpath='{.data.DB_PASSWORD}' | base64 -d   # decodes one value

kubectl exec deploy/web-app -- env | grep -E 'APP_|DB_'   # proves the values reached the container

Explanation for the viva:

- A ConfigMap holds non-sensitive settings outside the image, so you can change config without rebuilding.
- A Secret holds sensitive data. It is only base64-encoded, not encrypted, unless etcd encryption is turned on. It is still kept apart so access can be limited with RBAC.

You can also create both from the command line, which is quicker if you're short on time:
kubectl create configmap app-config --from-literal=APP_ENV=production --from-literal=APP_COLOR=blue
kubectl create secret generic app-secret --from-literal=DB_USER=admin --from-literal=DB_PASSWORD=S3cureP@ss

---

Task 5: Job (3 marks)

job.yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: one-time-task
spec:
  backoffLimit: 3 # retry at most 3 times if it fails
  template:
    spec:
      restartPolicy: Never    # Jobs must use Never or OnFailure
      containers:
      - name: task
        image: busybox:1.36
        command: ["sh", "-c", "echo 'Job started'; date; echo 'Task completed successfully'"]

kubectl apply -f job.yaml
kubectl get jobs # COMPLETIONS should show 1/1
kubectl wait --for=condition=complete job/one-time-task --timeout=60s # blocks until it finishes
kubectl get pods # the job's pod shows "Completed"
kubectl logs job/one-time-task                                # prints the task output

A Job runs pods until the task finishes successfully, then stops. Use it for one-off work like migrations or backups.

---

Task 6: CronJob (3 marks)

cronjob.yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: scheduled-task
spec:
  schedule: "*/1 * * * *" # every minute (min hour day month weekday)
  successfulJobsHistoryLimit: 3
  failedJobsHistoryLimit: 1
  jobTemplate:
    spec:
      template:
        spec:
          restartPolicy: OnFailure
          containers:
          - name: task
            image: busybox:1.36
            command: ["sh", "-c", "echo 'Scheduled run at'; date"]

kubectl apply -f cronjob.yaml
kubectl get cronjobs # shows the schedule and LAST SCHEDULE time
kubectl get jobs --watch # a new job appears every minute (Ctrl+C to stop)
kubectl logs job/<scheduled-task-xxxxx> # output of one run
kubectl create job manual-run --from=cronjob/scheduled-task # runs it now instead of waiting

A CronJob creates a Job on a cron schedule. Use it for recurring work like nightly backups or cleanup.

---

Task 7: Troubleshooting (4 marks)

You won't know in advance what the examiner breaks, so the method below matters more than any single fix.

Diagnosis steps, in order:
kubectl get pods # 1. what STATUS is the pod in?
kubectl describe pod <pod-name> # 2. read the Events at the bottom; the cause is usually there
kubectl logs <pod-name> # 3. the app's own error output
kubectl logs <pod-name> --previous                # 4. logs from the crashed run (for CrashLoopBackOff)
kubectl get events --sort-by=.metadata.creationTimestamp # 5. cluster-wide timeline
kubectl get endpoints web-app-svc # 6. is the Service connected to any pods?

Common planted faults:

┌───────────────────────────────────────────┬──────────────────────────────────────────────────┬──────────────────────────────────────────────────────────────┐
│ Symptom │ Cause │ Fix │
├───────────────────────────────────────────┼──────────────────────────────────────────────────┼──────────────────────────────────────────────────────────────┤
│ ImagePullBackOff / ErrImagePull │ wrong image name or tag │ kubectl set image deployment/web-app web=nginx:1.27 │
├───────────────────────────────────────────┼──────────────────────────────────────────────────┼──────────────────────────────────────────────────────────────┤
│ CrashLoopBackOff │ app crashes, or bad command/args │ check logs --previous, fix the command in the YAML, re-apply │
├───────────────────────────────────────────┼──────────────────────────────────────────────────┼──────────────────────────────────────────────────────────────┤
│ CreateContainerConfigError                │ the ConfigMap or Secret it references is missing │ kubectl apply -f configmap.yaml / secret.yaml                │
├───────────────────────────────────────────┼──────────────────────────────────────────────────┼──────────────────────────────────────────────────────────────┤
│ Pending │ resource requests too high, or no node fits │ describe pod, lower resources.requests │
├───────────────────────────────────────────┼──────────────────────────────────────────────────┼──────────────────────────────────────────────────────────────┤
│ Pods run but curl fails, endpoints <none> │ Service selector doesn't match pod labels        │ kubectl edit svc web-app-svc and fix the selector            │
├───────────────────────────────────────────┼──────────────────────────────────────────────────┼──────────────────────────────────────────────────────────────┤
│ Endpoints exist but curl fails            │ wrong targetPort │ change it to the container port │
└───────────────────────────────────────────┴──────────────────────────────────────────────────┴──────────────────────────────────────────────────────────────┘

Practise it yourself first:
kubectl set image deployment/web-app web=nginx:doesnotexist # break it on purpose (bad tag)
kubectl get pods # new pod shows ImagePullBackOff
kubectl describe pod <new-pod>                                # Events: "manifest unknown / not found"
kubectl rollout undo deployment/web-app # roll back to the last working version
kubectl rollout status deployment/web-app # check it is back to healthy
kubectl rollout history deployment/web-app                    # shows the revisions you moved between

---

Task 8: Demo and explanation (2 marks)

kubectl get all # Deployment, ReplicaSet, Pods, Service
kubectl get configmap,secret,jobs,cronjobs        # the remaining resources
curl $(minikube service web-app-svc --url)        # the app answers live

┌────────────────────┬───────────────────────────────────────────────────────────────────────────────┐
│ Resource │ Purpose here │
├────────────────────┼───────────────────────────────────────────────────────────────────────────────┤
│ Deployment │ keeps 2 replicas of the app running, with rolling updates and rollback        │
├────────────────────┼───────────────────────────────────────────────────────────────────────────────┤
│ ReplicaSet │ created by the Deployment; keeps the pod count correct                        │
├────────────────────┼───────────────────────────────────────────────────────────────────────────────┤
│ Pod                │ the running container │
├────────────────────┼───────────────────────────────────────────────────────────────────────────────┤
│ Service (NodePort) │ stable address and load balancing in front of the pods; exposed on port 30080 │
├────────────────────┼───────────────────────────────────────────────────────────────────────────────┤
│ ConfigMap │ non-sensitive config injected as env variables                                │
├────────────────────┼───────────────────────────────────────────────────────────────────────────────┤
│ Secret │ credentials injected as env variables, kept apart from config │
├────────────────────┼───────────────────────────────────────────────────────────────────────────────┤
│ Job                │ one-off task that runs to completion │
├────────────────────┼───────────────────────────────────────────────────────────────────────────────┤
│ CronJob            │ the same kind of task, run on a schedule │
└────────────────────┴───────────────────────────────────────────────────────────────────────────────┘

---

Saving output for submission

kubectl get all -o wide | tee outputs.txt                        # tee shows the output and saves it
kubectl get configmap,secret,jobs,cronjobs | tee -a outputs.txt  # -a appends to the file
kubectl describe deployment web-app | tee -a outputs.txt
kubectl logs job/one-time-task | tee -a outputs.txt
You'll still need to take screenshots of each step's output yourself.

Cleanup: kubectl delete -f . deletes everything created from the YAML files in this folder.

---

I haven't run any of this here, and the image is a placeholder. Check the real image's container port and set containerPort and targetPort to match, or the Service won't connect. I can write these YAML files into a cia3/ folder in your repo if that helps.
