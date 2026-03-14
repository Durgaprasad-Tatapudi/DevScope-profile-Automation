import sys
import os
import json

# Add backend path to sys.path so we can import app modules
# Assuming run from project root (c:\Users\durga\OneDrive\Desktop\DevScope)
sys.path.append(os.path.abspath("backend"))

try:
    from app.engines.recommendation_engine import generate_recommendation
    from app.engines.score_breakdown_engine import generate_breakdown
    from app.engines.identity_engine import analyze_identity
    print("Core engines imported successfully.")
except ImportError as e:
    print(f"Core Engine ImportError: {e}")
    sys.exit(1)

try:
    import openpyxl
    print("openpyxl available.")
except ImportError:
    print("WARNING: openpyxl not installed. Excel export will fail.")

try:
    import reportlab
    print("reportlab available.")
except ImportError:
    print("WARNING: reportlab not installed. PDF export will fail.")

# Test Recommendation Engine
print("Testing Recommendation Engine...")
rec = generate_recommendation(88.0, "low", 15, 95)
assert rec["hire_recommendation"] == "Strong Hire", f"Expected Strong Hire, got {rec['hire_recommendation']}"
rec2 = generate_recommendation(75.0, "medium", 5, 80)
assert rec2["hire_recommendation"] == "Consider", f"Expected Consider, got {rec2['hire_recommendation']}"
print("Recommendation Engine: OK")

# Test Score Breakdown
print("Testing Score Breakdown Engine...")
bd = generate_breakdown(
    {"total_solved": 500, "contest_rating": 1600, "ranking": 50000},
    {"badges_count": 3, "total_challenges_solved": 50}
)
total_w = sum(bd.values())
# Floating point tolerance
diff = abs(total_w - 100.0)
assert diff < 1.0, f"Weights sum weird: {total_w}"
print("Score Breakdown Engine: OK")

# Test Identity Engine Explanation
print("Testing Identity Engine...")
lc_data = {
    "profile_display_name": "John Doe",
    "username": "johndoe",
    "linkedin_url": "https://linkedin.com/in/john", 
    "github_url": "https://github.com/john"
}
hr_data = {
    "profile_display_name": "John Doe",
    "username": "johndoe123",
    "linkedin_url": "https://linkedin.com/in/john",
    "github_url": "https://github.com/john"
}
id_res = analyze_identity(lc_data, hr_data)
assert "identity_explanation" in id_res, "Missing identity_explanation key"
assert isinstance(id_res["identity_explanation"], list), "identity_explanation is not a list"
print(f"Identity Engine: OK (Score: {id_res['confidence_score']})")

print("ALL SYSTEMS GO.")
