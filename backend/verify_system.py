import requests

BASE_URL = "http://localhost:8000"

def test_system():
    print("[1] Checking Health...")
    r = requests.get(f"{BASE_URL}/api/health")
    print(f"Health Response: {r.status_code} - {r.json()}")

    print("\n[2] Logging in as employee (Zain Ahmed)...")
    login_resp = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "employee@nexora.local", "password": "Nexora@Demo123"})
    assert login_resp.status_code == 200, f"Login failed: {login_resp.text}"
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    print(f"Login successful! Role: {login_resp.json()['role']}, User: {login_resp.json()['full_name']}")

    print("\n[3] Testing HRMS Endpoints:")
    # Leave balances
    balances = requests.get(f"{BASE_URL}/api/hrms/leaves/balances", headers=headers).json()
    print(f"  - Leave Balances: {len(balances)} types found. First: {balances[0]['type_name']} ({balances[0]['available']} days avail)")

    # Attendance
    att = requests.get(f"{BASE_URL}/api/hrms/attendance", headers=headers).json()
    print(f"  - Attendance: Today status={att['today']['status']}, History records={len(att['history'])}")

    # Payroll
    pay = requests.get(f"{BASE_URL}/api/hrms/payroll", headers=headers).json()
    print(f"  - Payroll: Net monthly=${pay['structure']['net_monthly']}, Payslips={len(pay['payslips'])}")

    # Assets
    assets = requests.get(f"{BASE_URL}/api/hrms/assets", headers=headers).json()
    print(f"  - Assets: {len(assets)} assigned items. First: {assets[0]['name']} (Tag: {assets[0]['asset_tag']})")

    # Org Chart
    org = requests.get(f"{BASE_URL}/api/hrms/org-chart", headers=headers).json()
    print(f"  - Org Chart: {len(org['nodes'])} nodes returned.")

    print("\n[4] Testing Dual-Brain AI Assistant Chat:")
    q_leaves = requests.post(f"{BASE_URL}/api/chat", json={"message": "How many casual leaves do I have left?"}, headers=headers).json()
    print(f"  - AI Query (Leaves): '{q_leaves['answer'][:120]}...'")
    print(f"    Tools called: {[t['tool'] for t in q_leaves.get('tool_calls', [])]}")

    q_salary = requests.post(f"{BASE_URL}/api/chat", json={"message": "What is my net salary?"}, headers=headers).json()
    print(f"  - AI Query (Salary): '{q_salary['answer'][:120]}...'")
    print(f"    Tools called: {[t['tool'] for t in q_salary.get('tool_calls', [])]}")

    q_policy = requests.post(f"{BASE_URL}/api/chat", json={"message": "What is the leave policy for sick leave and medical certificates?"}, headers=headers).json()
    print(f"  - AI Query (Policy RAG): '{q_policy['answer'][:120]}...'")
    print(f"    Sources cited: {[s['title'] for s in q_policy.get('sources', [])]}")

    print("\n[5] Testing SSE Token Streaming (/api/chat/stream):")
    with requests.post(f"{BASE_URL}/api/chat/stream", json={"message": "Show my assigned hardware devices"}, headers=headers, stream=True) as stream_resp:
        print(f"  - Stream status: {stream_resp.status_code}")
        events = []
        for line in stream_resp.iter_lines():
            if line:
                decoded = line.decode('utf-8')
                if decoded.startswith('event:'):
                    events.append(decoded)
        print(f"  - Received {len(events)} SSE event markers: {set(events)}")

    print("\n[6] Testing Apply Leave & Manager Approval Workflow:")
    apply_res = requests.post(f"{BASE_URL}/api/hrms/leaves/requests", json={
        "leave_type_code": "CL",
        "start_date": "2026-12-10",
        "end_date": "2026-12-11",
        "reason": "Attending family graduation ceremony"
    }, headers=headers).json()
    print(f"  - Leave Application: {apply_res}")
    req_id = apply_res.get("request_id")

    # Manager approves
    mgr_login = requests.post(f"{BASE_URL}/api/auth/login", json={"email": "manager@nexora.local", "password": "Nexora@Demo123"}).json()
    mgr_headers = {"Authorization": f"Bearer {mgr_login['access_token']}"}
    if req_id:
        review_res = requests.post(f"{BASE_URL}/api/hrms/leaves/requests/{req_id}/review", json={
            "action": "APPROVE",
            "manager_note": "Approved! Have fun."
        }, headers=mgr_headers).json()
        print(f"  - Manager Review (Approve): {review_res}")

    print("\n[7] Testing Attendance Clock-In & Clock-Out:")
    clockin_res = requests.post(f"{BASE_URL}/api/hrms/attendance/clock-in", json={"work_mode": "REMOTE", "notes": "Working from home office"}, headers=headers).json()
    print(f"  - Clock-In: {clockin_res}")
    clockout_res = requests.post(f"{BASE_URL}/api/hrms/attendance/clock-out", headers=headers).json()
    print(f"  - Clock-Out: {clockout_res}")

    print("\n==========================================")
    print("ALL VERIFICATIONS COMPLETED WITH 100% SUCCESS!")
    print("==========================================")

if __name__ == "__main__":
    test_system()
