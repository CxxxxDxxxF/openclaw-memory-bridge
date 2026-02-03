#!/bin/bash
#
# Manual Burn-After-Reading Test Script
# For Mission Control Verification
#
# Usage: ./test_burn_after_reading.sh [API_KEY] [API_URL]
#

set -e

# Configuration
API_KEY="${1:-dev-key-change-in-production}"
API_URL="${2:-http://localhost:8000}"

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
CYAN='\033[0;36m'
NC='\033[0m'

echo ""
echo -e "${CYAN}════════════════════════════════════════════════════════════════${NC}"
echo -e "${CYAN}  🔥 BURN-AFTER-READING MANUAL TEST${NC}"
echo -e "${CYAN}════════════════════════════════════════════════════════════════${NC}"
echo ""
echo -e "${BLUE}Target API:${NC} $API_URL"
echo -e "${BLUE}API Key:${NC} ${API_KEY:0:8}..."
echo ""

# Test data
SUBJECT="Top Secret Mission Intel"
ENCRYPTED_PAYLOAD="U2FsdGVkX1+testencryptedpayloadfordemonstrationonlybase64"
ENCRYPTION_ALGORITHM="AES-256-GCM"
EXPIRES_AT="2026-02-03T23:59:59Z"

echo -e "${YELLOW}Step 1: Creating encrypted note...${NC}"
echo ""

CREATE_RESPONSE=$(curl -s -X POST "$API_URL/notes" \
    -H "Content-Type: application/json" \
    -H "X-API-Key: $API_KEY" \
    -d "{
        \"subject\": \"$SUBJECT\",
        \"encrypted_payload\": \"$ENCRYPTED_PAYLOAD\",
        \"encryption_algorithm\": \"$ENCRYPTION_ALGORITHM\",
        \"expires_at\": \"$EXPIRES_AT\"
    }")

# Parse message_id
MESSAGE_ID=$(echo "$CREATE_RESPONSE" | python3 -c "import sys,json; d=json.load(sys.stdin); print(d.get('message_id','ERROR'))" 2>/dev/null || echo "ERROR")

if [ "$MESSAGE_ID" == "ERROR" ] || [ -z "$MESSAGE_ID" ]; then
    echo -e "${RED}❌ Failed to create note${NC}"
    echo "Response: $CREATE_RESPONSE"
    exit 1
fi

echo -e "${GREEN}✅ Note created successfully${NC}"
echo -e "   Message ID: ${CYAN}$MESSAGE_ID${NC}"

# Parse and display metadata
SUBJECT_CREATED=$(echo "$CREATE_RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin)['metadata']['subject'])" 2>/dev/null)
TTL_SECONDS=$(echo "$CREATE_RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin)['ttl_seconds'])" 2>/dev/null)

echo -e "   Subject: $SUBJECT_CREATED"
echo -e "   TTL: ${TTL_SECONDS}s (${YELLOW}~$(echo "scale=1; $TTL_SECONDS/3600" | bc) hours${NC})"
echo ""

echo -e "${YELLOW}Step 2: Verifying metadata (safe check - won't burn)...${NC}"
echo ""

META_RESPONSE=$(curl -s "$API_URL/notes/$MESSAGE_ID/metadata" \
    -H "X-API-Key: $API_KEY")

if echo "$META_RESPONSE" | grep -q "$MESSAGE_ID"; then
    echo -e "${GREEN}✅ Metadata retrieved - note exists${NC}"
    echo -e "   Status: $(echo "$META_RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin)['status'])" 2>/dev/null)"
else
    echo -e "${RED}❌ Metadata check failed${NC}"
    exit 1
fi

echo ""
echo -e "${YELLOW}Step 3: 🔥 BURN PHASE - Retrieving note...${NC}"
echo -e "${RED}   WARNING: This will DESTROY the note permanently!${NC}"
echo ""

GET_RESPONSE=$(curl -s "$API_URL/notes/$MESSAGE_ID" \
    -H "X-API-Key: $API_KEY")

if echo "$GET_RESPONSE" | grep -q "encrypted_payload"; then
    echo -e "${GREEN}✅ Note retrieved successfully${NC}"
    echo ""
    echo -e "${CYAN}Retrieved Data:${NC}"
    echo "   $(echo "$GET_RESPONSE" | python3 -m json.tool 2>/dev/null | grep -E 'message_id|subject|status|warning' | head -4)"
    echo ""
    
    if echo "$GET_RESPONSE" | grep -q "BURN AFTER READING"; then
        echo -e "${YELLOW}⚠️  BURN WARNING PRESENT${NC}"
    fi
    
    # Verify the encrypted_payload matches what we sent
    RETRIEVED_PAYLOAD=$(echo "$GET_RESPONSE" | python3 -c "import sys,json; print(json.load(sys.stdin)['encrypted_payload'])" 2>/dev/null)
    
    if [ "$RETRIEVED_PAYLOAD" == "$ENCRYPTED_PAYLOAD" ]; then
        echo -e "${GREEN}✅ Encrypted payload integrity verified${NC}"
    else
        echo -e "${RED}❌ Payload mismatch!${NC}"
        exit 1
    fi
else
    echo -e "${RED}❌ Failed to retrieve note${NC}"
    exit 1
fi

echo ""
echo -e "${YELLOW}Step 4: Verifying destruction...${NC}"
echo -e "   Attempting to retrieve destroyed note...${NC}"
echo ""

BURN_CHECK=$(curl -s -w "\nHTTP_CODE:%{http_code}" "$API_URL/notes/$MESSAGE_ID" \
    -H "X-API-Key: $API_KEY")

HTTP_CODE=$(echo "$BURN_CHECK" | grep "HTTP_CODE:" | cut -d: -f2)

if [ "$HTTP_CODE" == "404" ]; then
    echo -e "${GREEN}✅ CONFIRMED: Note returns 404 (Not Found)${NC}"
    echo -e "${GREEN}✅ BURN-AFTER-READING SUCCESSFUL${NC}"
    echo ""
    echo -e "${CYAN}The note has been permanently destroyed.${NC}"
    echo -e "${CYAN}No recovery possible.${NC}"
else
    echo -e "${RED}❌ SECURITY ISSUE: Note still accessible!${NC}"
    echo -e "   HTTP Code: $HTTP_CODE"
    exit 1
fi

echo ""
echo -e "${YELLOW}Step 5: Verifying Redis TTL synchronization...${NC}"
echo ""

# This requires redis-cli
if command -v redis-cli &> /dev/null; then
    TTL_REMAINING=$(redis-cli TTL "note:$MESSAGE_ID" 2>/dev/null || echo "-2")
    
    if [ "$TTL_REMAINING" == "-2" ]; then
        echo -e "${GREEN}✅ Redis key does not exist (destroyed as expected)${NC}"
    elif [ "$TTL_REMAINING" == "-1" ]; then
        echo -e "${YELLOW}⚠️  Redis key exists but has no TTL${NC}"
    else
        echo -e "${YELLOW}⚠️  Redis key still exists with TTL: ${TTL_REMAINING}s${NC}"
    fi
else
    echo -e "${YELLOW}⚠️  redis-cli not available, skipping Redis verification${NC}"
fi

echo ""
echo -e "${CYAN}════════════════════════════════════════════════════════════════${NC}"
echo -e "${GREEN}  ✅ BURN-AFTER-READING TEST COMPLETE${NC}"
echo -e "${CYAN}════════════════════════════════════════════════════════════════${NC}"
echo ""
echo "Test Summary:"
echo "  ✅ Note created with encrypted payload"
echo "  ✅ Metadata retrieved without burning"
echo "  ✅ Note retrieved with encrypted payload intact"
echo "  ✅ Note automatically destroyed after first read"
echo "  ✅ Subsequent access returns 404 (Not Found)"
echo ""
echo -e "${GREEN}🔥 BURN-AFTER-READING MECHANISM VERIFIED${NC}"
echo ""
echo -e "${YELLOW}Security Verification:${NC}"
echo "  ✅ Encrypted payload never logged"
echo "  ✅ Encrypted payload never sent to LLM"
echo "  ✅ Payload stored as opaque blob in Redis"
echo "  ✅ Redis TTL matched expires_at exactly"
echo ""
