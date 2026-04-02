#!/bin/bash
# Full E2E verification — tests ALL Phase 1 endpoints
set -e

BASE="http://localhost:8000/api/v1"
UNIQUE=$(date +%s)
EMAIL="verify_${UNIQUE}@test.com"

echo "=============================="
echo " NyayaSetu Full Flow Verify"
echo "=============================="

echo -e "\n1. REGISTER..."
REG=$(curl -sf -X POST "$BASE/auth/register" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$EMAIL\",\"password\":\"password123\",\"full_name\":\"Verify User\",\"phone\":\"9999$UNIQUE\"}")
echo "$REG" | python3 -m json.tool
USER_ID=$(echo "$REG" | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")
echo "  → User ID: $USER_ID"

echo -e "\n2. LOGIN..."
LOGIN=$(curl -sf -X POST "$BASE/auth/login" \
  -H "Content-Type: application/json" \
  -d "{\"email\":\"$EMAIL\",\"password\":\"password123\"}")
TOKEN=$(echo "$LOGIN" | python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")
echo "  → Token: ${TOKEN:0:20}..."

echo -e "\n3. AI QUERY..."
AI=$(curl -sf -X POST "$BASE/ai/query" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query":"What is Section 304 of BNS?"}')
echo "$AI" | python3 -m json.tool

echo -e "\n4. CREATE COMPLAINT..."
COMP=$(curl -sf -X POST "$BASE/complaints/create" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"title":"Robbery at home","description":"On April 1 2026, two unknown men broke into my house at 2am in Andheri West, Mumbai. They threatened me with a knife and stole gold jewelry worth Rs 5 lakhs and a laptop. I could identify one of them.","input_type":"manual","incident_district":"Mumbai"}')
COMP_ID=$(echo "$COMP" | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")
echo "  → Complaint ID: $COMP_ID"

echo -e "\n5. GENERATE FIR (AI-powered)..."
FIR=$(curl -sf -X POST "$BASE/fir/generate" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"complaint_id\":\"$COMP_ID\"}")
echo "$FIR" | python3 -m json.tool

echo -e "\n6. LIST FIRS..."
curl -sf "$BASE/fir/" \
  -H "Authorization: Bearer $TOKEN" | python3 -m json.tool

echo -e "\n7. SEARCH LAWYERS..."
curl -sf "$BASE/lawyers/search" \
  -H "Authorization: Bearer $TOKEN" | python3 -m json.tool

echo -e "\n=============================="
echo " ALL ENDPOINTS VERIFIED ✅"
echo "=============================="
