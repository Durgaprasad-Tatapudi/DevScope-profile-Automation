
import requests
import json
import sys

# API Base URL
API_URL = "http://localhost:8000/analyze"

# Test Payload
PAYLOAD = {
    "leetcode_url": "https://leetcode.com/u/neal_wu",  # Known user (usually)
    "hackerrank_url": ""
}

def verify_response():
    print(f"Testing {API_URL}...")
    try:
        response = requests.post(API_URL, json=PAYLOAD, timeout=15)
        response.raise_for_status()
        data = response.json()
        
        if not data.get("success"):
            print("❌ API returned success=False")
            print(data)
            return

        analysis = data.get("data")
        if not analysis:
            print("❌ No 'data' field in response")
            return

        # Check for required top-level keys
        required_keys = [
            "identity", "overall_score", "score_breakdown", 
            "leetcode_metrics", "hackerrank_metrics", 
            "risk_analysis", "classification", "recommendation"
        ]
        
        missing = [k for k in required_keys if k not in analysis]
        if missing:
            print(f"❌ Missing keys in AnalysisData: {missing}")
        else:
            print("✅ Top-level keys present.")

        # Check identity fields
        identity = analysis.get("identity", {})
        id_keys = ["display_name", "confidence_score", "identity_status", "name_confidence"]
        missing_id = [k for k in id_keys if k not in identity]
        
        if missing_id:
            print(f"❌ Missing keys in Identity: {missing_id}")
        else:
            print(f"✅ Identity fields present. Display Name: '{identity.get('display_name')}'")

        print("Verification Complete.")
        
    except Exception as e:
        print(f"❌ Error: {e}")

def verify_bulk():
    print(f"\nTesting {API_URL.replace('/analyze', '/analyze-bulk')}...")
    csv_content = "leetcode_url,hackerrank_url\nhttps://leetcode.com/u/neal_wu,\n"
    files = {'file': ('test.csv', csv_content, 'text/csv')}
    
    try:
        response = requests.post(
            API_URL.replace('/analyze', '/analyze-bulk'),
            files=files,
            timeout=30
        )
        response.raise_for_status()
        data = response.json()
        
        if not data.get("success"):
            print("❌ Bulk API returned success=False")
            print(data)
            return

        results = data.get("results", [])
        if not results:
            print("❌ No data returned in bulk response")
            print(f"Full response: {json.dumps(data, indent=2)}")
            return

        first = results[0]
        print(f"✅ Bulk Row 1: {first.get('display_label')} | Score: {first.get('overall_score')}")
        
        # Check detailed analysis data in bulk response
        analysis = first.get("analysis_data", {})
        if not analysis.get("identity"):
             print("❌ Missing 'identity' in bulk analysis_data")
        else:
             print("✅ Identity info present in bulk analysis_data")

    except Exception as e:
        print(f"❌ Bulk Error: {e}")

if __name__ == "__main__":
    verify_response()
    verify_bulk()
