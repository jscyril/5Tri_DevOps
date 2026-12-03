#!/bin/bash
# creates (or updates) the Jenkins job from job-config.xml; needs: kubectl port-forward -n cicd svc/jenkins 8080:8080
set -euo pipefail
J=http://localhost:8080
PW=$(kubectl exec -n cicd jenkins-0 -c jenkins -- cat /run/secrets/additional/chart-admin-password)
JAR=$(mktemp); trap 'rm -f $JAR' EXIT
CRUMB=$(curl -sf -c $JAR -u admin:$PW $J/crumbIssuer/api/json | jq -r '.crumbRequestField+":"+.crumb')
if curl -sf -b $JAR -u admin:$PW $J/job/unit-converter-cd/api/json >/dev/null; then
  curl -sf -b $JAR -u admin:$PW -H "$CRUMB" -H 'Content-Type: application/xml' --data-binary @"$(dirname $0)/job-config.xml" $J/job/unit-converter-cd/config.xml
  echo "updated job unit-converter-cd"
else
  curl -sf -b $JAR -u admin:$PW -H "$CRUMB" -H 'Content-Type: application/xml' --data-binary @"$(dirname $0)/job-config.xml" "$J/createItem?name=unit-converter-cd"
  echo "created job unit-converter-cd"
fi
