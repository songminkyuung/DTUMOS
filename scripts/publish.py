#!/usr/bin/env python
"""
DTUMOS PyPI Publishing Script

Usage:
    # Test upload to TestPyPI
    python scripts/publish.py --test

    # Production upload to PyPI
    python scripts/publish.py --prod

Requirements:
    - PyPI account: https://pypi.org/account/register/
    - API token: https://pypi.org/manage/account/token/
    - Set environment variables or use .pypirc file
"""

import subprocess
import sys
import shutil
from pathlib import Path


def clean_build():
    """Clean previous build artifacts."""
    dirs_to_clean = ['build', 'dist', 'src/dtumos.egg-info']
    for dir_name in dirs_to_clean:
        path = Path(dir_name)
        if path.exists():
            shutil.rmtree(path)
            print(f"Cleaned: {dir_name}")


def build():
    """Build the package."""
    print("\n[BUILD] Building package...")
    result = subprocess.run([sys.executable, '-m', 'build'], capture_output=False)
    if result.returncode != 0:
        print("[ERROR] Build failed!")
        sys.exit(1)
    print("[BUILD] Success!")


def check():
    """Check package with twine."""
    print("\n[CHECK] Validating package...")
    result = subprocess.run(['twine', 'check', 'dist/*'], shell=True)
    if result.returncode != 0:
        print("[ERROR] Package validation failed!")
        sys.exit(1)
    print("[CHECK] Passed!")


def upload(test=True):
    """Upload to PyPI."""
    if test:
        print("\n[UPLOAD] Uploading to TestPyPI...")
        cmd = ['twine', 'upload', '--repository', 'testpypi', 'dist/*']
    else:
        print("\n[UPLOAD] Uploading to PyPI (PRODUCTION)...")
        response = input("Are you sure? (yes/no): ")
        if response.lower() != 'yes':
            print("Aborted.")
            return
        cmd = ['twine', 'upload', 'dist/*']

    subprocess.run(cmd, shell=True)


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Publish DTUMOS to PyPI')
    parser.add_argument('--test', action='store_true', help='Upload to TestPyPI')
    parser.add_argument('--prod', action='store_true', help='Upload to PyPI (production)')
    parser.add_argument('--build-only', action='store_true', help='Build only, no upload')
    parser.add_argument('--no-clean', action='store_true', help='Skip cleaning')
    args = parser.parse_args()

    if not args.no_clean:
        clean_build()

    build()
    check()

    if args.build_only:
        print("\n[DONE] Build complete. Packages in dist/")
        return

    if args.test:
        upload(test=True)
        print("\n[DONE] Test upload complete!")
        print("Install with: pip install -i https://test.pypi.org/simple/ dtumos")
    elif args.prod:
        upload(test=False)
        print("\n[DONE] Production upload complete!")
        print("Install with: pip install dtumos")
    else:
        print("\n[INFO] Build complete. Use --test or --prod to upload.")
        print("  --test: Upload to TestPyPI (for testing)")
        print("  --prod: Upload to PyPI (production)")


if __name__ == '__main__':
    main()
