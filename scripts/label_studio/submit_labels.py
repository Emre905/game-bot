"""
For some reasons, when you import tasks.json to label-studio, each task needs to be submitted individually.
This script does that automatically.
Get your API key from Account & Settings -> Personal Access Token
"""


import getpass
import requests
from urllib.parse import urljoin

BASE_URL = "http://localhost:8080"
PROJECT_ID = 3
MODEL_VERSION = "alpha-bounds-v1"
PAGE_SIZE = 100

# Authentication: use "Token" for a legacy token,
# or "Bearer" for a Personal Access Token.
token = getpass.getpass("Label Studio Personal Access Token: ")

response = requests.post(
    f"{BASE_URL}/api/token/refresh",
    json={"refresh": token},
)
response.raise_for_status()

access_token = response.json()["access"]

session = requests.Session()
session.headers.update({
    "Authorization": f"Bearer {access_token}",
    "Content-Type": "application/json",
})

def api_get(path):
    response = session.get(urljoin(BASE_URL, path))
    response.raise_for_status()
    return response.json()

def api_post(path, payload):
    response = session.post(urljoin(BASE_URL, path), json=payload)
    response.raise_for_status()
    return response.json()

# Identify the current Label Studio user.
user = api_get("/api/current-user/whoami")
user_id = user["id"]

# Retrieve all tasks, including predictions and annotations.
tasks = []
page = 1

while True:
    data = api_get(
        f"/api/tasks/?project={PROJECT_ID}"
        f"&fields=all&page={page}&page_size={PAGE_SIZE}"
    )

    if isinstance(data, list):
        batch = data
    else:
        batch = data.get("results", data.get("tasks", []))

    if not batch:
        break

    tasks.extend(batch)

    if len(batch) < PAGE_SIZE:
        break

    page += 1

print(f"\nTasks retrieved: {len(tasks)}")

# Prepare conversions without changing anything yet.
conversions = []
skipped_annotated = 0
skipped_no_prediction = 0

for task in tasks:
    predictions = task.get("predictions") or []
    annotations = task.get("annotations") or []

    # Never overwrite or duplicate existing annotations.
    if annotations:
        skipped_annotated += 1
        continue

    matching = [
        p for p in predictions
        if p.get("model_version") == MODEL_VERSION
        and p.get("result")
    ]

    if not matching:
        skipped_no_prediction += 1
        continue

    prediction = matching[-1]

    labels = []
    for region in prediction["result"]:
        value = region.get("value", {})
        labels.extend(value.get("rectanglelabels", []))

    conversions.append({
        "task_id": task["id"],
        "prediction_id": prediction.get("id"),
        "result": prediction["result"],
        "labels": labels,
    })

print(f"Predictions ready: {len(conversions)}")
print(f"Skipped (already annotated): {skipped_annotated}")
print(f"Skipped (no matching prediction): {skipped_no_prediction}")

print("\nPreview:")
for item in conversions[:10]:
    print(
        f"Task {item['task_id']}: "
        f"{item['labels']} "
        f"(prediction {item['prediction_id']})"
    )

if not conversions:
    print("\nNothing to convert.")
    raise SystemExit

confirmation = input(
    "\nType APPLY to create these annotations: "
).strip()

if confirmation != "APPLY":
    print("Cancelled. No annotations were created.")
    raise SystemExit

created = 0
failed = 0

for item in conversions:
    payload = {
        "task": item["task_id"],
        "completed_by": user_id,
        "result": item["result"],
        "lead_time": 0,
        "was_cancelled": False,
    }

    if item["prediction_id"] is not None:
        payload["parent_prediction"] = item["prediction_id"]

    try:
        api_post(
            f"/api/tasks/{item['task_id']}/annotations/",
            payload
        )
        created += 1
        print(f"[{created}/{len(conversions)}] Created for task {item['task_id']}")

    except Exception as error:
        failed += 1
        print(f"FAILED task {item['task_id']}: {error}")

print("\nFinished.")
print(f"Annotations created: {created}")
print(f"Failed: {failed}")
