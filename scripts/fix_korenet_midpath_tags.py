#!/usr/bin/env py -3
"""Clean fixer for korenetsacr mid-path tags.

Creates .bak backups when writing. Dry-run prints unified diffs.
"""
import argparse
import difflib
import re
from pathlib import Path

PATTERN = re.compile(r"korenetsacr\.azurecr\.io/korenet:7\.7\.7/([A-Za-z0-9_.\-]+)(?::[A-Za-z0-9_.\-]+|@[A-Za-z0-9:]+)?")


def fix_text(text: str):
    changed = False
    new_text, n = PATTERN.subn(r"korenetsacr.azurecr.io/korenet/\1:7.7.7", text)
    if n:
        changed = True
    text = new_text

    lines = text.splitlines(keepends=True)
    out = []
    i = 0
    repo_re = re.compile(r"^(?P<prefix>\s*repository:\s*)(?P<quote>[\"']?)(?P<repo>korenetsacr\.azurecr\.io/korenet:7\.7\.7/(?P<svc>[A-Za-z0-9_.\-]+))(?(quote)(?P=quote))\s*$")
    tag_re = re.compile(r"^(?P<prefix>\s*tag:\s*)(?P<quote>[\"']?)(?P<tag>[^\"']+)(?(quote)(?P=quote))\s*$")

    while i < len(lines):
        line = lines[i]
        m = repo_re.match(line)
        if m:
            prefix = m.group('prefix')
            quote = m.group('quote') or '"'
            svc = m.group('svc')
            out.append(f"{prefix}{quote}korenetsacr.azurecr.io/korenet/{svc}{quote}\n")
            changed = True

            j = i + 1
            while j < len(lines) and lines[j].strip() == '':
                out.append(lines[j])
                j += 1

            inserted = False
            if j < len(lines):
                tm = tag_re.match(lines[j])
                if tm:
                    tprefix = tm.group('prefix')
                    tquote = tm.group('quote') or '"'
                    out.append(f"{tprefix}{tquote}7.7.7{tquote}\n")
                    j += 1
                    inserted = True

            if not inserted:
                base_indent = re.match(r"^(\s*)", m.group('prefix')).group(1)
                out.append(f"{base_indent}tag: \"7.7.7\"\n")

            i = j
            continue

        out.append(line)
        i += 1

    return ''.join(out), changed


def process_file(path: Path, apply: bool):
    try:
        data = path.read_bytes()
    except Exception:
        return False, "<read-error>"
    if b"\0" in data:
        return False, "<binary-skip>"
    try:
        text = data.decode('utf-8')
    except Exception:
        try:
            text = data.decode('latin-1')
        except Exception:
            return False, "<decode-skip>"

    new_text, changed = fix_text(text)
    if not changed:
        return False, "<no-change>"
    if not apply:
        diff = '\n'.join(difflib.unified_diff(text.splitlines(), new_text.splitlines(), fromfile=str(path), tofile=str(path) + " (fixed)", lineterm=''))
        return True, diff

    bak = path.with_suffix(path.suffix + '.bak') if path.suffix else Path(str(path) + '.bak')
    try:
        bak.write_bytes(data)
        path.write_text(new_text, encoding='utf-8')
    except Exception as e:
        return False, f"<write-error:{e}>"
    return True, "<updated>"


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--apply', action='store_true')
    p.add_argument('--path', default='.')
    p.add_argument('--max-diff-files', type=int, default=20)
    args = p.parse_args()

    root = Path(args.path)
    files = list(root.rglob('*'))
    modified = []
    diffs = []
    for fp in files:
        if fp.is_dir():
            continue
        if any(part.startswith('.git') for part in fp.parts):
            continue
        if fp.suffix == '.bak' or fp.name.endswith('.bak'):
            continue
        if fp.samefile(Path(__file__)):
            continue
        ok, info = process_file(fp, args.apply)
        if ok:
            if args.apply:
                modified.append(str(fp))
            else:
                diffs.append(info)

    if args.apply:
        print(f"Applied fixes to {len(modified)} files (backups created with .bak suffix).")
        for f in modified[:200]:
            print(f)
    else:
        print(f"Dry-run: {len(diffs)} files would be changed.")
        for i, d in enumerate(diffs[:args.max_diff_files]):
            print('--- diff #{} ---'.format(i+1))
            print(d)


if __name__ == '__main__':
    main()
#!/usr/bin/env py -3
"""Clean fixer for korenetsacr mid-path tags.

Creates .bak backups when writing. Dry-run prints unified diffs.
"""
import argparse
import difflib
import re
from pathlib import Path

PATTERN = re.compile(r"korenetsacr\.azurecr\.io/korenet:7\.7\.7/([A-Za-z0-9_.\-]+)(?::[A-Za-z0-9_.\-]+|@[A-Za-z0-9:]+)?")


def fix_text(text: str):
    changed = False
    new_text, n = PATTERN.subn(r"korenetsacr.azurecr.io/korenet/\1:7.7.7", text)
    if n:
        changed = True
    text = new_text

    lines = text.splitlines(keepends=True)
    out = []
    i = 0
    repo_re = re.compile(r"^(?P<prefix>\s*repository:\s*)(?P<quote>[\"']?)(?P<repo>korenetsacr\.azurecr\.io/korenet:7\.7\.7/(?P<svc>[A-Za-z0-9_.\-]+))(?(quote)(?P=quote))\s*$")
    tag_re = re.compile(r"^(?P<prefix>\s*tag:\s*)(?P<quote>[\"']?)(?P<tag>[^\"']+)(?(quote)(?P=quote))\s*$")

    while i < len(lines):
        line = lines[i]
        m = repo_re.match(line)
        if m:
            prefix = m.group('prefix')
            quote = m.group('quote') or '"'
            svc = m.group('svc')
            out.append(f"{prefix}{quote}korenetsacr.azurecr.io/korenet/{svc}{quote}\n")
            changed = True

            j = i + 1
            while j < len(lines) and lines[j].strip() == '':
                out.append(lines[j])
                j += 1

            inserted = False
            if j < len(lines):
                tm = tag_re.match(lines[j])
                if tm:
                    tprefix = tm.group('prefix')
                    tquote = tm.group('quote') or '"'
                    out.append(f"{tprefix}{tquote}7.7.7{tquote}\n")
                    j += 1
                    inserted = True

            if not inserted:
                base_indent = re.match(r"^(\s*)", m.group('prefix')).group(1)
                out.append(f"{base_indent}tag: \"7.7.7\"\n")

            i = j
            continue

        out.append(line)
        i += 1

    return ''.join(out), changed


def process_file(path: Path, apply: bool):
    try:
        data = path.read_bytes()
    except Exception:
        return False, "<read-error>"
    if b"\0" in data:
        return False, "<binary-skip>"
    try:
        text = data.decode('utf-8')
    except Exception:
        try:
            text = data.decode('latin-1')
        except Exception:
            return False, "<decode-skip>"

    new_text, changed = fix_text(text)
    if not changed:
        return False, "<no-change>"
    if not apply:
        diff = '\n'.join(difflib.unified_diff(text.splitlines(), new_text.splitlines(), fromfile=str(path), tofile=str(path) + " (fixed)", lineterm=''))
        return True, diff

    bak = path.with_suffix(path.suffix + '.bak') if path.suffix else Path(str(path) + '.bak')
    try:
        bak.write_bytes(data)
        path.write_text(new_text, encoding='utf-8')
    except Exception as e:
        return False, f"<write-error:{e}>"
    return True, "<updated>"


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--apply', action='store_true')
    p.add_argument('--path', default='.')
    p.add_argument('--max-diff-files', type=int, default=20)
    args = p.parse_args()

    root = Path(args.path)
    files = list(root.rglob('*'))
    modified = []
    diffs = []
    for fp in files:
        if fp.is_dir():
            continue
        if any(part.startswith('.git') for part in fp.parts):
            continue
        if fp.suffix == '.bak' or fp.name.endswith('.bak'):
            continue
        if fp.samefile(Path(__file__)):
            continue
        ok, info = process_file(fp, args.apply)
        if ok:
            if args.apply:
                modified.append(str(fp))
            else:
                diffs.append(info)

    if args.apply:
        print(f"Applied fixes to {len(modified)} files (backups created with .bak suffix).")
        for f in modified[:200]:
            print(f)
    else:
        print(f"Dry-run: {len(diffs)} files would be changed.")
        for i, d in enumerate(diffs[:args.max_diff_files]):
            print('--- diff #{} ---'.format(i+1))
            print(d)


if __name__ == '__main__':
    main()
    # lines = text.splitlines(keepends=True)
    # out = []
    # i = 0
    # repo_re = re.compile(r"^(?P<prefix>\s*repository:\s*)(?P<quote>[\"']?)(?P<repo>korenetsacr\.azurecr\.io/korenet:7\.7\.7/(?P<svc>[A-Za-z0-9_.\-]+))(?(quote)(?P=quote))\s*$")
    # tag_re = re.compile(r"^(?P<prefix>\s*tag:\s*)(?P<quote>[\"']?)(?P<tag>[^\"']+)(?(quote)(?P=quote))\s*$")

    # while i < len(lines):
    #                 line = lines[i]
    #                 m = repo_re.match(line)
    #                 if m:
    #                     prefix = m.group('prefix')
    #                     quote = m.group('quote') or '"'
    #                     svc = m.group('svc')
    #                     out.append(f"{prefix}{quote}korenetsacr.azurecr.io/korenet/{svc}{quote}\n")
    #                     changed = True

    #                     j = i + 1
    #                     while j < len(lines) and lines[j].strip() == '':
    #                         out.append(lines[j])
    #                         j += 1

    #                     inserted = False
    #                     if j < len(lines):
    #                         tm = tag_re.match(lines[j])
    #                         if tm:
    #                             tprefix = tm.group('prefix')
    #                             tquote = tm.group('quote') or '"'
    #                             out.append(f"{tprefix}{tquote}7.7.7{tquote}\n")
    #                             j += 1
    #                             inserted = True

    #                     if not inserted:
    #                         base_indent = re.match(r"^(\s*)", m.group('prefix')).group(1)
    #                         out.append(f"{base_indent}tag: \"7.7.7\"\n")

    #                     i = j
    #                     continue

    #                 out.append(line)
    #                 i += 1

    #             return ''.join(out), changed


# def process_file(path: Path, apply: bool):
#     try:
#         data = path.read_bytes()
#     except Exception:
#         return False, "<read-error>"
#     if b"\0" in data:
#         return False, "<binary-skip>"
#     try:
#         text = data.decode('utf-8')
#     except Exception:
#         try:
#             text = data.decode('latin-1')
#         except Exception:
#             return False, "<decode-skip>"

#     new_text, changed = fix_text(text)
#     if not changed:
#         return False, "<no-change>"
#     if not apply:
#         diff = '\n'.join(difflib.unified_diff(text.splitlines(), new_text.splitlines(), fromfile=str(path), tofile=str(path) + " (fixed)", lineterm=''))
#         return True, diff

#     bak = path.with_suffix(path.suffix + '.bak') if path.suffix else Path(str(path) + '.bak')
#     try:
#         bak.write_bytes(data)
#         path.write_text(new_text, encoding='utf-8')
#     except Exception as e:
#         return False, f"<write-error:{e}>"
#     return True, "<updated>"


#         def main():
#             p = argparse.ArgumentParser()
#             p.add_argument('--apply', action='store_true')
#             p.add_argument('--path', default='.')
#             p.add_argument('--max-diff-files', type=int, default=20)
#             args = p.parse_args()

#             root = Path(args.path)
#             files = list(root.rglob('*'))
#             modified = []
#             diffs = []
#             for fp in files:
#                 if fp.is_dir():
#                     continue
#                 if any(part.startswith('.git') for part in fp.parts):
#                     continue
#                 if fp.suffix == '.bak' or fp.name.endswith('.bak'):
#                     continue
#                 if fp.samefile(Path(__file__)):
#                     continue
#                 ok, info = process_file(fp, args.apply)
#                 if ok:
#                     if args.apply:
#                         modified.append(str(fp))
#                     else:
#                         diffs.append(info)

#             if args.apply:
#                 print(f"Applied fixes to {len(modified)} files (backups created with .bak suffix).")
#                 for f in modified[:200]:
#                     print(f)
#             else:
#                 print(f"Dry-run: {len(diffs)} files would be changed.")
#                 for i, d in enumerate(diffs[:args.max_diff_files]):
#                     print('--- diff #{} ---'.format(i+1))
#                     print(d)


#         if __name__ == '__main__':
#             main()
#             except Exception:
#                 try:
#                     text = data.decode('latin-1')
#                 except Exception:
#                     return False, "<decode-skip>"

#             new_text, changed = fix_text(text)
#             if not changed:
#                 return False, "<no-change>"
#             if not apply:
#                 diff = '\n'.join(difflib.unified_diff(text.splitlines(), new_text.splitlines(), fromfile=str(path), tofile=str(path) + " (fixed)", lineterm=''))
#                 return True, diff

#             bak = path.with_suffix(path.suffix + '.bak') if path.suffix else Path(str(path) + '.bak')
#             try:
#                 bak.write_bytes(data)
#                 path.write_text(new_text, encoding='utf-8')
#             except Exception as e:
#                 return False, f"<write-error:{e}>"
#             return True, "<updated>"


#         def main():
#             p = argparse.ArgumentParser()
#             p.add_argument('--apply', action='store_true')
#             p.add_argument('--path', default='.')
#             p.add_argument('--max-diff-files', type=int, default=20)
#             args = p.parse_args()

#             root = Path(args.path)
#             files = list(root.rglob('*'))
#             modified = []
#             diffs = []
#             for fp in files:
#                 if fp.is_dir():
#                     continue
#                 if any(part.startswith('.git') for part in fp.parts):
#                     continue
#                 if fp.suffix == '.bak' or fp.name.endswith('.bak'):
#                     continue
#                 ok, info = process_file(fp, args.apply)
#                 if ok:
#                     if args.apply:
#                         modified.append(str(fp))
#                     else:
#                         diffs.append(info)

#             if args.apply:
#                 print(f"Applied fixes to {len(modified)} files (backups created with .bak suffix).")
#                 for f in modified[:200]:
#                     print(f)
#             else:
#                 print(f"Dry-run: {len(diffs)} files would be changed.")
#                 for i, d in enumerate(diffs[:args.max_diff_files]):
#                     print('--- diff #{} ---'.format(i+1))
#                     print(d)


#         if __name__ == '__main__':
#             main()
#     )

    tag_re = re.compile(r"^(?P<prefix>\s*tag:\s*)(?P<quote>[\"']?)(?P<tag>[^\"']+)(?(quote)(?P=quote))\s*$")



    while i < len(lines):

        line = lines[i]

        m = repo_re.match(line)

        if m:

            indent_prefix = m.group('prefix')

            quote = m.group('quote') or '"'

            svc = m.group('svc')

            # Write repository without the mid-path tag

            new_repo = f"{indent_prefix}{quote}korenetsacr.azurecr.io/korenet/{svc}{quote}\n"

            out_lines.append(new_repo)

            changed = True



            # Look ahead for tag line (skip blank lines in between)

            j = i + 1

            while j < len(lines) and lines[j].strip() == '':

                out_lines.append(lines[j])

                j += 1



            inserted = False

            if j < len(lines):

                tm = tag_re.match(lines[j])

                if tm:

                    tprefix = tm.group('prefix')

                    tquote = tm.group('quote') or '"'

                    out_lines.append(f"{tprefix}{tquote}7.7.7{tquote}\n")

                    j += 1

                    inserted = True



            if not inserted:

                base_indent = re.match(r"^(\s*)", m.group('prefix')).group(1)

                out_lines.append(f"{base_indent}tag: \"7.7.7\"\n")



            i = j

            continue



        out_lines.append(line)

        i += 1



    final_text = ''.join(out_lines)

    return final_text, changed





def process_file(path: Path, apply: bool) -> (bool, str):
    pass

    try:

        data = path.read_bytes()

    except Exception:

        return False, "<read-error>"



    if b"\0" in data:

        return False, "<binary-skip>"



    try:

        text = data.decode("utf-8")

    except Exception:

        try:

            text = data.decode("latin-1")

        except Exception:

            return False, "<decode-skip>"



    new_text, changed = fix_text(text)

    if not changed:

        return False, "<no-change>"



    if not apply:

        diff = "\n".join(difflib.unified_diff(text.splitlines(), new_text.splitlines(), fromfile=str(path), tofile=str(path) + " (fixed)", lineterm=""))

        return True, diff



    bak = path.with_suffix(path.suffix + ".bak") if path.suffix else Path(str(path) + ".bak")

    try:

        bak.write_bytes(data)

        path.write_text(new_text, encoding="utf-8")

    except Exception as e:

        return False, f"<write-error:{e}>"



    return True, "<updated>"





def main():
    """Fix korenetsacr mid-path tags across the repository"""
    parser = argparse.ArgumentParser(description="Fix korenetsacr mid-path tags")

    parser.add_argument("--apply", action="store_true", help="Write changes (creates .bak files). Default is dry-run.")

    parser.add_argument("--path", default='.', help="Path to repository root")

    parser.add_argument("--max-diff-files", type=int, default=20, help="Max number of diffs to show in dry-run")

    args = parser.parse_args()



    root = Path(args.path)

    files = list(root.rglob("*"))

    modified = []

    diffs = []



    for p in files:

        if p.is_dir():

            continue

        if any(part.startswith('.git') for part in p.parts):

            continue

        if p.suffix == '.bak' or p.name.endswith('.bak'):

            continue



        ok, info = process_file(p, args.apply)

        if ok:

            if args.apply:

                modified.append(str(p))

            else:

                diffs.append(info)



    if args.apply:

        print(f"Applied fixes to {len(modified)} files (backups created with .bak suffix).")

        for f in modified[:200]:

            print(f)

    else:

        print(f"Dry-run: {len(diffs)} files would be changed.")

        for i, d in enumerate(diffs[: args.max_diff_files]):

            print("--- diff #{} ---".format(i + 1))

            print(d)





if __name__ == '__main__':

    main()







    files = list(root.rglob("*"))







    modified = []







    diffs = []















    for p in files:







        if p.is_dir():







            continue







        # skip git and backup files







        if any(part.startswith('.git') for part in p.parts):







            continue







        if p.suffix == '.bak' or p.name.endswith('.bak'):







            continue















        ok, info = process_file(p, args.apply)







        if ok:







            if args.apply:







                modified.append(str(p))







            else:







                diffs.append(info)



                # Handle inline malformed images like:



                #   korenetsacr.azurecr.io/korenet/api:7.7.7



                inline_pattern = re.compile(r"korenetsacr\.azurecr\.io/korenet:7\.7\.7/([A-Za-z0-9_.\-]+)(?::[A-Za-z0-9_.\-]+|@[A-Za-z0-9:]+)?")







                new_text = inline_pattern.sub(r"korenetsacr.azurecr.io/korenet/\1:7.7.7", text)







                # Handle YAML repository + tag pairs where repository contains the mid-path tag:



                #   repository: korenetsacr.azurecr.io/korenet/api:7.7.7



                #   tag: "1.0.8"



    if args.apply:







        print(f"Applied fixes to {len(modified)} files (backups created with .bak suffix).")







        for f in modified[:200]:







            print(f)







    else:







        print(f"Dry-run: {len(diffs)} files would be changed.")







        for i, d in enumerate(diffs[: args.max_diff_files]):







            print("--- diff #{} ---".format(i + 1))







            print(d)























if __name__ == '__main__':







    main()







