#!/bin/bash
BASE="http://localhost:8000/api/v1"
UNIQUE=$(date +%s)
EMAIL="verify_${UNIQUE}@test.com"

echo "Register & Login for context..."
curl -s -X POST "$BASE/auth/register" -H "Content-Type: application/json" -d "{\"email\":\"$EMAIL\",\"password\":\"password123\",\"full_name\":\"Test\",\"phone\":\"12345\"}" > /dev/null
TOKEN=$(curl -s -X POST "$BASE/auth/login" -H "Content-Type: application/json" -d "{\"email\":\"$EMAIL\",\"password\":\"password123\"}" | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

echo -e "\n1. Empty AI Query (Validation Test)"
curl -i -s -X POST "$BASE/ai/query" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"query":""}' | grep HTTP

echo -e "\n2. Missing required fields in Complaint"
curl -i -s -X POST "$BASE/complaints/create" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d '{"title":"Only title, no desc"}' | grep HTTP

echo -e "\n3. Invalid JWT token"
curl -i -s -X POST "$BASE/ai/query" -H "Authorization: Bearer FAKE_TOKEN" -H "Content-Type: application/json" -d '{"query":"Test"}' | grep HTTP

echo -e "\n4. Generate FIR against random UUID complaint (Not found scenario)"
curl -i -s -X POST "$BASE/fir/generate" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" -d "{\"complaint_id\":\"00000000-0000-0000-0000-000000000000\"}" | grep HTTP

