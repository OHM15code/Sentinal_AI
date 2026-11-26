import json
import urllib.request
import urllib.error

BASE_URL = "http://127.0.0.1:8000"

SAMPLE_INCIDENT = {
    "month": 7,
    "day_of_week": "Friday",
    "hour": 23,
    "latitude": 41.881832,
    "longitude": -87.623177,
    "location_description": "STREET",
    "domestic": False,
    "description": "AUTOMOBILE"
}


def make_post_request(endpoint: str, payload: dict):
    url = f"{BASE_URL}{endpoint}"
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as e:
        print(f"Error connecting to {url}: {e}")
        return None


def make_get_request(endpoint: str):
    url = f"{BASE_URL}{endpoint}"
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as e:
        print(f"Error connecting to {url}: {e}")
        return None


if __name__ == "__main__":
    print("=" * 70)
    print(" Chicago Crime Classification & LLM Keypoints / Explanation Test")
    print("=" * 70)

    # 1. Health check
    print("\n[1] Health Check (GET /health):")
    health = make_get_request("/health")
    print(json.dumps(health, indent=2))

    if not health:
        print("\nMake sure the server is running with:")
        print("  uvicorn backend.main:app --reload")
        exit(1)

    # 2. Single Category Prediction
    print("\n[2] Single-Category Prediction (POST /predict):")
    prediction = make_post_request("/predict", SAMPLE_INCIDENT)
    print(json.dumps(prediction, indent=2))

    # 3. LLM Keypoint Extraction in Good Form
    print("\n[3] LLM Keypoint Extraction (POST /extract-keypoints):")
    keypoints = make_post_request("/extract-keypoints", SAMPLE_INCIDENT)
    if keypoints:
        print(f"\nExecutive Summary: {keypoints.get('incident_summary')}")
        print("\nKey Takeaways:")
        for t in keypoints.get("key_takeaways", []):
            print(f"  • {t}")
        print("\nFormatted Report Preview:")
        print("-" * 50)
        print(keypoints.get("formatted_report"))
        print("-" * 50)

    # 4. LLM Decision Explanation
    print("\n[4] LLM Decision Explanation (POST /explain):")
    explanation = make_post_request("/explain", SAMPLE_INCIDENT)
    if explanation:
        print("\nFormatted Explanation Preview:")
        print("-" * 50)
        print(explanation.get("formatted_explanation"))
        print("-" * 50)

    # 5. Composite Predict-and-Explain
    print("\n[5] Composite Endpoint (POST /predict-and-explain):")
    composite = make_post_request("/predict-and-explain", SAMPLE_INCIDENT)
    if composite:
        print(f"Predicted Category: {composite['prediction']['predicted_primary_type']}")
        print(f"Confidence: {composite['prediction']['confidence'] * 100:.1f}%")
        print("\nUnified Intelligence Report Preview:")
        print("=" * 60)
        print(composite.get("formatted_report"))
        print("=" * 60)
