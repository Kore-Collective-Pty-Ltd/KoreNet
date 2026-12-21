import sys, os, subprocess
from multiprocessing import Pool

def check(path):
    try:
        with open(path, "rb") as f:
            data = f.read()
        compile(data, path, "exec")
        return (path, None)
    except Exception as e:
        return (path, f"{type(e).__name__}: {e}")

def main():
    out = subprocess.run(["git", "ls-files", "-z", "*.py"], capture_output=True).stdout
    paths = [p for p in out.decode("utf-8", "surrogateescape").split("\0") if p]
    print(f"TOTAL {len(paths)}", flush=True)
    fails = []
    with Pool(16) as pool:
        for i, (path, err) in enumerate(pool.imap_unordered(check, paths, chunksize=64)):
            if err:
                fails.append((path, err))
            if (i + 1) % 5000 == 0:
                print(f"PROGRESS {i+1}/{len(paths)} fails={len(fails)}", flush=True)
    with open("_w28_failures.txt", "w", encoding="utf-8") as f:
        for path, err in sorted(fails):
            f.write(f"{path}\t{err}\n")
    print(f"DONE total={len(paths)} fails={len(fails)}", flush=True)

if __name__ == "__main__":
    main()
