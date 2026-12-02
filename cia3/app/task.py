# One-off / scheduled task run by the Job and CronJob using the same image.
import datetime
import os

print(f"[{datetime.datetime.now():%Y-%m-%d %H:%M:%S}] Task started")
print(f"Environment: {os.getenv('APP_ENV', 'not set')}")
print("Generating report... done")
print("Task completed successfully")
