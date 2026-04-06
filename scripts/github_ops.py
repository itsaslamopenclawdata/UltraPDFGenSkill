#!/usr/bin/env python3
"""
github_ops.py — UltraPDFGen GitHub Operations

Enhanced GitHub operations for the 100x capacity PDF generation system.
Supports: reading, writing, file management, and repository operations.
"""

import base64
import json
import os
import subprocess
import urllib.request
import urllib.error
from datetime import datetime
from pathlib import Path

# === Configuration ===
CONFIG_PATH = Path(__file__).parent.parent / "config" / "config.json"

def load_config():
    """Load UltraPDFGen configuration"""
    with open(CONFIG_PATH, "r") as f:
        return json.load(f)

def get_github_token():
    """Get GitHub token from environment or config"""
    token = os.environ.get("GITHUB_TOKEN", "")
    if not token:
        # Try reading from git credential
        try:
            result = subprocess.run(
                ["git", "config", "user.token"],
                capture_output=True, text=True,
                cwd=os.environ.get("USERPROFILE", "~")
            )
            if result.returncode == 0:
                token = result.stdout.strip()
        except:
            pass
    if not token:
        print("ERROR: GITHUB_TOKEN not set. Set env var or git config.")
        return None
    return token

# === GitHub API Helpers ===

def gh_api(endpoint, method="GET", data=None, token=None):
    """Make GitHub API call via gh CLI"""
    token = token or get_github_token()
    cmd = ["gh", "api", endpoint]
    
    if method != "GET":
        cmd.insert(2, "--method")
        cmd.insert(3, method)
    
    if data:
        cmd.extend(["--field", f"message={data.get('message', 'Update')}"])
    
    result = subprocess.run(
        cmd,
        capture_output=True, text=True,
        env={**os.environ, "GH_TOKEN": token, "GITHUB_TOKEN": token}
    )
    
    if result.returncode != 0:
        raise Exception(f"gh api failed: {result.stderr}")
    
    return json.loads(result.stdout) if result.stdout else {}

def gh_api_raw(endpoint, method="GET", data=None, token=None):
    """Make raw GitHub API call with body data"""
    token = token or get_github_token()
    url = f"https://api.github.com{endpoint}"
    
    payload = json.dumps(data).encode() if data else None
    
    req = urllib.request.Request(url, data=payload, method=method)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    if data and method != "GET":
        req.add_header("Content-Type", "application/json")
    
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        raise Exception(f"GitHub API error {e.code}: {error_body}")

# === File Operations ===

def read_file_from_github(repo, file_path, branch="main", token=None):
    """Read a file from GitHub repo"""
    token = token or get_github_token()
    
    endpoint = f"/repos/{repo}/contents/{file_path}?ref={branch}"
    
    result = subprocess.run(
        ["gh", "api", endpoint],
        capture_output=True, text=True,
        env={**os.environ, "GH_TOKEN": token, "GITHUB_TOKEN": token}
    )
    
    if result.returncode != 0:
        raise Exception(f"Failed to read {file_path}: {result.stderr}")
    
    data = json.loads(result.stdout)
    
    if data.get("encoding") == "base64":
        content = base64.b64decode(data["content"]).decode("utf-8")
    else:
        content = data.get("content", "")
    
    return {
        "content": content,
        "sha": data.get("sha"),
        "path": data["path"],
        "name": data["name"],
        "size": data.get("size", 0)
    }

def list_files_in_repo(repo, path="/", branch="main", token=None):
    """List all files in a repo folder"""
    token = token or get_github_token()
    
    endpoint = f"/repos/{repo}/contents/{path}?ref={branch}"
    
    result = subprocess.run(
        ["gh", "api", endpoint],
        capture_output=True, text=True,
        env={**os.environ, "GH_TOKEN": token, "GITHUB_TOKEN": token}
    )
    
    if result.returncode != 0:
        raise Exception(f"Failed to list {path}: {result.stderr}")
    
    return json.loads(result.stdout)

def check_file_exists(repo, file_path, branch="main", token=None):
    """Check if a file exists and get its SHA"""
    token = token or get_github_token()
    
    endpoint = f"/repos/{repo}/contents/{file_path}?ref={branch}"
    
    result = subprocess.run(
        ["gh", "api", endpoint],
        capture_output=True, text=True,
        env={**os.environ, "GH_TOKEN": token, "GITHUB_TOKEN": token}
    )
    
    if result.returncode == 0:
        data = json.loads(result.stdout)
        return True, data.get("sha")
    else:
        return False, None

def write_file_to_github(repo, file_path, content, branch="main", sha=None, token=None):
    """Write a file (PDF or any content) to GitHub repo"""
    token = token or get_github_token()
    
    url = f"https://api.github.com/repos/{repo}/contents/{file_path}"
    
    payload = {
        "message": f"UltraPDFGen: Auto-generated ultra-premium PDF",
        "content": content if isinstance(content, str) else content.decode("base64") if isinstance(content, bytes) else base64.b64encode(content).decode("utf-8"),
        "branch": branch
    }
    
    if sha:
        payload["sha"] = sha
    
    data = json.dumps(payload).encode()
    
    req = urllib.request.Request(url, data=data, method="PUT")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    req.add_header("Content-Type", "application/json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        error_body = e.read().decode()
        raise Exception(f"Failed to write {file_path}: {error_body}")

def ensure_folder_exists(repo, folder_path, branch="main", token=None):
    """Ensure a folder exists in the repo"""
    try:
        files = list_files_in_repo(repo, folder_path, branch, token)
        return True
    except:
        pass
    
    keep_file = f"{folder_path.rstrip('/')}/.gitkeep"
    return write_file_to_github(
        repo, keep_file,
        "# UltraPDFGen Output Folder\n",
        branch, None, token
    )

def get_next_version_path(repo, base_path, original_name, branch="main", token=None):
    """Get the next available version path for UltraPDF output"""
    date_str = datetime.now().strftime("%Y-%m-%d")
    base_filename = f"{date_str}-{original_name.replace('.md', '')}-ultra"
    
    if not base_path.endswith("/"):
        base_path = base_path + "/"
    
    version = 1
    while True:
        if version == 1:
            filename = f"{base_filename}.pdf"
        else:
            filename = f"{base_filename}-v{version}.pdf"
        
        exists, sha = check_file_exists(repo, f"{base_path}{filename}", branch, token)
        if not exists:
            return f"{base_path}{filename}", sha
        version += 1
        if version > 1000:
            raise Exception("Too many versions, manual cleanup needed")

# === Main Entry Points ===

def read_input_file(filename):
    """Read the input .md file — main entry for UltraPDFGen skill"""
    config = load_config()
    repo = config["input"]["repo"]
    branch = config["input"]["branch"]
    
    print(f"[UltraPDFGen] Reading {filename} from {repo}/{branch}...")
    
    file_data = read_file_from_github(repo, filename, branch)
    
    print(f"[UltraPDFGen] Read {len(file_data['content'])} characters from {filename}")
    
    return {
        "content": file_data["content"],
        "sha": file_data["sha"],
        "original_filename": filename,
        "repo": repo,
        "branch": branch
    }

def save_output_pdf(pdf_content, original_filename, quality_seal="APPROVED"):
    """Save the generated UltraPDF back to GitHub"""
    config = load_config()
    output_repo = config["output"]["repo"]
    output_folder = config["output"]["folder"]
    branch = config["output"]["branch"]
    
    print(f"[UltraPDFGen] Saving ultra-premium PDF to {output_repo}/{output_folder}...")
    print(f"[UltraPDFGen] Quality Seal: {quality_seal}")
    
    # Ensure folder exists
    try:
        ensure_folder_exists(output_repo, output_folder, branch)
    except:
        pass
    
    # Get next version path
    output_path, existing_sha = get_next_version_path(
        output_repo, output_folder,
        original_filename, branch
    )
    
    # Encode PDF as base64
    if isinstance(pdf_content, bytes):
        b64_content = base64.b64encode(pdf_content).decode("utf-8")
    else:
        b64_content = pdf_content
    
    # Write to GitHub
    commit_message = f"UltraPDFGen: Auto-generated ultra-premium PDF (Quality: {quality_seal})"
    result = write_file_to_github(
        output_repo, output_path,
        b64_content, branch, existing_sha
    )
    
    print(f"[UltraPDFGen] UltraPDF saved: {output_path}")
    print(f"[UltraPDFGen] Commit: {result.get('commit', {}).get('html_url', 'N/A')}")
    
    return {
        "path": output_path,
        "commit_url": result.get("commit", {}).get("html_url"),
        "sha": result.get("content", {}).get("sha"),
        "quality_seal": quality_seal
    }

# === CLI Interface ===

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="UltraPDFGen GitHub Operations")
    parser.add_argument("action", choices=["read", "write", "list", "check"])
    parser.add_argument("--file", help="Filename for read action")
    parser.add_argument("--path", help="Repo path for list/check actions")
    
    args = parser.parse_args()
    
    if args.action == "read" and args.file:
        result = read_input_file(args.file)
        print(json.dumps(result, indent=2))
    elif args.action == "write":
        print("Use ultrapdfgen.py to save output — it handles generation and saving")
    elif args.action == "list":
        config = load_config()
        files = list_files_in_repo(config["input"]["repo"], args.path or "/")
        print(json.dumps(files, indent=2))
    elif args.action == "check":
        config = load_config()
        exists, sha = check_file_exists(config["output"]["repo"], args.path)
        print(f"Exists: {exists}, SHA: {sha}")
