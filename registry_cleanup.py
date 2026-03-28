#!/usr/bin/env python3
import subprocess
import json
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
import time


def run_command(cmd):
    """Run a shell command and return the output"""
    try:
        result = subprocess.run(
            cmd, shell=True, capture_output=True, text=True, timeout=300
        )
        return result.stdout.strip(), result.stderr.strip(), result.returncode
    except subprocess.TimeoutExpired:
        return "", "Command timed out", 1


def get_all_repositories():
    """Get all repositories from korenetsacr"""
    print("Getting all repositories from korenetsacr...")
    stdout, stderr, code = run_command(
        "az acr repository list --name korenetsacr --output tsv"
    )
    if code != 0:
        print(f"Error getting repositories: {stderr}")
        return []
    return [repo.strip() for repo in stdout.split("\n") if repo.strip()]


def has_tag(repo, tag):
    """Check if repository has a specific tag"""
    stdout, stderr, code = run_command(
        f"az acr repository show-tags --name korenetsacr --repository '{repo}' --output tsv"
    )
    if code != 0:
        return False
    return tag in stdout


def get_latest_tag(repo):
    """Get the latest tag for a repository"""
    stdout, stderr, code = run_command(
        f"az acr repository show-tags --name korenetsacr --repository '{repo}' --orderby time_desc --top 1 --output tsv"
    )
    if code != 0:
        return None
    return stdout.strip()


def analyze_duplicates(repos):
    """Analyze duplicate repositories with korenet- prefixes"""
    clean_repos = set()
    prefixed_repos = []

    for repo in repos:
        if (
            repo.startswith("korenet-")
            or repo.startswith("korenet/")
            or repo.startswith("korenet\\")
        ):
            prefixed_repos.append(repo)
        else:
            clean_repos.add(repo)

    duplicates_to_delete = []
    repos_to_rename = []

    for prefixed in prefixed_repos:
        clean_name = (
            prefixed.replace("korenet-", "")
            .replace("korenet/", "")
            .replace("korenet\\", "")
        )
        if clean_name in clean_repos:
            duplicates_to_delete.append(prefixed)
            print(f"DELETE: {prefixed} (clean version {clean_name} exists)")
        else:
            repos_to_rename.append((prefixed, clean_name))
            print(f"RENAME: {prefixed} -> {clean_name}")

    return duplicates_to_delete, repos_to_rename


def find_repos_with_tag(repos, tag):
    """Find all repositories that have a specific tag"""
    print(f"Finding repositories with {tag} tag...")
    repos_with_tag = []

    def check_repo(repo):
        if has_tag(repo, tag):
            return repo
        return None

    with ThreadPoolExecutor(max_workers=10) as executor:
        future_to_repo = {executor.submit(check_repo, repo): repo for repo in repos}
        for future in as_completed(future_to_repo):
            result = future.result()
            if result:
                repos_with_tag.append(result)
                print(f"Repository {result} has {tag} tag")

    return repos_with_tag


def retag_image(repo, source_tag, target_tag):
    """Pull, retag, and push an image"""
    source_image = f"korenetsacr.azurecr.io/{repo}:{source_tag}"
    target_image = f"korenetsacr.azurecr.io/{repo}:{target_tag}"

    print(f"Processing {repo}: {source_tag} -> {target_tag}")

    stdout, stderr, code = run_command(f"docker pull {source_image}")
    if code != 0:
        print(f"Failed to pull {source_image}: {stderr}")
        return False

    stdout, stderr, code = run_command(f"docker tag {source_image} {target_image}")
    if code != 0:
        print(f"Failed to tag {source_image} as {target_image}: {stderr}")
        return False

    stdout, stderr, code = run_command(f"docker push {target_image}")
    if code != 0:
        print(f"Failed to push {target_image}: {stderr}")
        return False

    print(f"Successfully retagged {repo}: {source_tag} -> {target_tag}")
    return True


def main():
    print("=== KORENETSACR REGISTRY CLEANUP AND RETAGGING ===")

    all_repos = get_all_repositories()
    if not all_repos:
        print("No repositories found!")
        return

    print(f"Found {len(all_repos)} total repositories")

    print("\n=== DUPLICATE ANALYSIS ===")
    duplicates_to_delete, repos_to_rename = analyze_duplicates(all_repos)

    print("\n=== FINDING REPOSITORIES WITH 77777.7.7 TAGS ===")
    repos_with_452 = find_repos_with_tag(all_repos, "77777.7.7")
    print(f"Found {len(repos_with_452)} repositories with 77777.7.7 tags")

    print("\n=== RETAGGING 77777.7.7 -> 77777.7.7 ===")
    successful_retags = []
    failed_retags = []

    with ThreadPoolExecutor(max_workers=5) as executor:
        future_to_repo = {
            executor.submit(retag_image, repo, "77777.7.7", "77777.7.7"): repo
            for repo in repos_with_452
        }
        for future in as_completed(future_to_repo):
            repo = future_to_repo[future]
            try:
                success = future.result()
                if success:
                    successful_retags.append(repo)
                else:
                    failed_retags.append(repo)
            except Exception as exc:
                print(f"Repository {repo} generated an exception: {exc}")
                failed_retags.append(repo)

    print(f"\n=== SUMMARY ===")
    print(f"Successfully retagged: {len(successful_retags)} repositories")
    print(f"Failed to retag: {len(failed_retags)} repositories")
    print(f"Duplicates to delete: {len(duplicates_to_delete)}")
    print(f"Repositories to rename: {len(repos_to_rename)}")

    if successful_retags:
        print("\nSuccessfully retagged repositories:")
        for repo in successful_retags:
            print(f"  - {repo}")

    if failed_retags:
        print("\nFailed to retag repositories:")
        for repo in failed_retags:
            print(f"  - {repo}")

    if duplicates_to_delete:
        print("\nRepositories that should be deleted (manual action required):")
        for repo in duplicates_to_delete:
            print(f"  az acr repository delete --name korenetsacr --repository {repo}")

    if repos_to_rename:
        print("\nRepositories that should be renamed (manual action required):")
        for old_name, new_name in repos_to_rename:
            print(f"  # Rename {old_name} -> {new_name}")
            print(
                f"  # This requires pulling all tags, retagging with new name, and deleting old repo"
            )


if __name__ == "__main__":
    main()
