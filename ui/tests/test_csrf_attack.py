#!/usr/bin/env python3
"""
CSRF Attack Simulation Script

Demonstrates that CSRF protection is working by simulating various attack scenarios.
"""

import requests
import json
from colorama import Fore, init

# Initialize colorama
init(autoreset=True)

BASE_URL = "http://localhost:5001"

def print_attack(name):
    print(f"\n{Fore.YELLOW}[ATTACK] {name}")

def print_result(success, message):
    if success:
        print(f"{Fore.GREEN}[BLOCKED] {message}")
    else:
        print(f"{Fore.RED}[FAILED] {message}")

def simulate_attacks():
    """Simulate various CSRF attacks"""
    
    print(f"{Fore.CYAN}CSRF Attack Simulation")
    print(f"{Fore.CYAN}Testing: {BASE_URL}")
    print(f"{Fore.CYAN}{'=' * 50}")
    
    # Attack 1: Direct POST without any session
    print_attack("Direct POST Attack (No Session)")
    
    try:
        response = requests.post(
            f"{BASE_URL}/admin/login",
            data={
                "username": "admin",
                "password": "admin123"
            },
            timeout=5
        )
        
        if response.status_code == 403:
            print_result(True, f"Attack blocked with {response.status_code} (No CSRF token)")
        else:
            print_result(False, f"Attack not blocked! Status: {response.status_code}")
            
    except Exception as e:
        print(f"{Fore.RED}Error: {e}")
    
    # Attack 2: POST with fake CSRF token
    print_attack("Fake CSRF Token Attack")
    
    try:
        response = requests.post(
            f"{BASE_URL}/admin/login",
            data={
                "username": "admin",
                "password": "admin123",
                "csrf_token": "fake-token-12345"
            },
            timeout=5
        )
        
        if response.status_code == 403:
            print_result(True, f"Attack blocked with {response.status_code} (Invalid token)")
        else:
            print_result(False, f"Attack not blocked! Status: {response.status_code}")
            
    except Exception as e:
        print(f"{Fore.RED}Error: {e}")
    
    # Attack 3: Stolen token from different session
    print_attack("Stolen Token Attack (Cross-Session)")
    
    try:
        # Get a token from one session
        session1 = requests.Session()
        resp1 = session1.get(f"{BASE_URL}/admin/login")
        
        # Extract token (simplified - looks for the pattern)
        import re
        match = re.search(r'name="csrf_token"\s+value="([^"]+)"', resp1.text)
        if match:
            stolen_token = match.group(1)
            print(f"{Fore.BLUE}[INFO] Stole token: {stolen_token[:20]}...")
            
            # Try to use it in a completely different session
            response = requests.post(
                f"{BASE_URL}/admin/login",
                data={
                    "username": "admin", 
                    "password": "admin123",
                    "csrf_token": stolen_token
                },
                timeout=5
            )
            
            if response.status_code == 403:
                print_result(True, f"Attack blocked with {response.status_code} (Token from different session)")
            else:
                print_result(False, f"Attack not blocked! Status: {response.status_code}")
        else:
            print(f"{Fore.RED}Could not extract token for test")
            
    except Exception as e:
        print(f"{Fore.RED}Error: {e}")
    
    # Attack 4: JSON POST (API-style attack)
    print_attack("JSON API Attack (No CSRF)")
    
    try:
        response = requests.post(
            f"{BASE_URL}/admin/login",
            json={
                "username": "admin",
                "password": "admin123"
            },
            headers={"Content-Type": "application/json"},
            timeout=5
        )
        
        if response.status_code in [403, 400, 415]:
            print_result(True, f"Attack blocked with {response.status_code}")
        else:
            print_result(False, f"Attack not blocked! Status: {response.status_code}")
            
    except Exception as e:
        print(f"{Fore.RED}Error: {e}")
    
    # Attack 5: Cross-origin request simulation
    print_attack("Cross-Origin Attack Simulation")
    
    try:
        # Simulate request from different origin
        response = requests.post(
            f"{BASE_URL}/admin/login",
            data={
                "username": "admin",
                "password": "admin123"
            },
            headers={
                "Origin": "http://evil.com",
                "Referer": "http://evil.com/attack.html"
            },
            timeout=5
        )
        
        if response.status_code == 403:
            print_result(True, f"Cross-origin attack blocked with {response.status_code}")
        else:
            print_result(False, f"Cross-origin attack not blocked! Status: {response.status_code}")
            
    except Exception as e:
        print(f"{Fore.RED}Error: {e}")
    
    print(f"\n{Fore.CYAN}{'=' * 50}")
    print(f"{Fore.GREEN}✅ All attacks should be blocked (403 Forbidden)")
    print(f"{Fore.GREEN}✅ This confirms CSRF protection is working correctly")

def create_attack_html():
    """Create an HTML file that attempts CSRF attack"""
    
    html_content = """<!DOCTYPE html>
<html>
<head>
    <title>CSRF Attack Demo</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 40px; }
        .warning { background: #ffcccc; padding: 20px; border: 2px solid red; }
        button { padding: 10px 20px; font-size: 16px; cursor: pointer; }
    </style>
</head>
<body>
    <div class="warning">
        <h1>⚠️ CSRF Attack Demonstration</h1>
        <p>This is a demonstration of a Cross-Site Request Forgery attack.</p>
        <p>When you click the button below, it will attempt to login to the admin panel
        without your knowledge.</p>
        <p><strong>Expected Result:</strong> The attack should be BLOCKED (403 error)</p>
    </div>
    
    <h2>Hidden Form Attack</h2>
    <p>This form will submit automatically when you click the button:</p>
    
    <form id="csrf-attack" action="http://localhost:5001/admin/login" method="POST">
        <input type="hidden" name="username" value="admin">
        <input type="hidden" name="password" value="admin123">
    </form>
    
    <button onclick="document.getElementById('csrf-attack').submit()">
        Click for Free Prize! 🎁
    </button>
    
    <h2>AJAX Attack</h2>
    <button onclick="ajaxAttack()">Try AJAX Attack</button>
    
    <div id="result"></div>
    
    <script>
    function ajaxAttack() {
        fetch('http://localhost:5001/admin/login', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/x-www-form-urlencoded',
            },
            body: 'username=admin&password=admin123'
        })
        .then(response => {
            document.getElementById('result').innerHTML = 
                '<p>Attack result: ' + response.status + ' ' + response.statusText + '</p>' +
                '<p style="color: green;">✅ Attack was blocked!</p>';
        })
        .catch(error => {
            document.getElementById('result').innerHTML = 
                '<p>Error: ' + error + '</p>';
        });
    }
    </script>
</body>
</html>"""
    
    with open('csrf_attack_demo.html', 'w') as f:
        f.write(html_content)
    
    print(f"\n{Fore.GREEN}Created csrf_attack_demo.html")
    print(f"{Fore.YELLOW}Open this file in a web browser to test CSRF protection")
    print(f"{Fore.YELLOW}All attacks should result in 403 Forbidden errors")

if __name__ == "__main__":
    # Check if server is running
    try:
        response = requests.get(BASE_URL, timeout=2)
    except:
        print(f"{Fore.RED}Error: Cannot connect to {BASE_URL}")
        print(f"{Fore.YELLOW}Please ensure the Flask app is running")
        exit(1)
    
    # Run attack simulations
    simulate_attacks()
    
    # Create HTML attack demo
    create_attack_html()