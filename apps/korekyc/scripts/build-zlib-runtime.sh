set -eu
cd /native
tar -xzf zlib.tar.gz
cd zlib-1.3.2
./configure --prefix=/usr/local
make -j2
cc -O2 -I. /checks/zlib-regression.c -L. -Wl,-rpath,/usr/local/lib -lz -o /native/zlib-regression
set +e
LD_LIBRARY_PATH=/native/zlib-1.3.2 /native/zlib-regression stalled-write
baseline_status=$?
set -e
test "$baseline_status" -eq 42
patch --batch --fuzz=0 -p1 < /native/gzwrite-fix.patch
make -j2
make check
LD_LIBRARY_PATH=/native/zlib-1.3.2 /native/zlib-regression
cd /native
tar -xJf node.tar.xz
cd node-v22.23.2
./configure --shared-zlib --shared-zlib-includes=/native/zlib-1.3.2 --shared-zlib-libpath=/native/zlib-1.3.2 --without-npm --without-corepack
make -j8
triplet=$(gcc -dumpmachine)
library_dir="/runtime-root/usr/lib/$triplet"
test -f "$library_dir/libz.so.1.3.1"
rm "$library_dir/libz.so.1.3.1" "$library_dir/libz.so.1"
install -m 755 /native/zlib-1.3.2/libz.so.1.3.2 "$library_dir/libz.so.1.3.2"
ln -s libz.so.1.3.2 "$library_dir/libz.so.1"
mkdir -p /runtime-root/usr/local/bin /runtime-root/usr/share/korekyc
install -m 755 out/Release/node /runtime-root/usr/local/bin/node
install -m 755 /native/zlib-regression /runtime-root/usr/local/bin/korekyc-zlib-check
cp /native/zlib-1.3.2/README /runtime-root/usr/share/korekyc/zlib-README
LIBRARY_PATH="$library_dir/libz.so.1.3.2" node --input-type=module -e '
import {readFileSync,writeFileSync} from "node:fs";
import {createHash} from "node:crypto";
const hash = path => createHash("sha256").update(readFileSync(path)).digest("hex");
writeFileSync("/runtime-root/usr/share/korekyc/zlib-provenance.json", JSON.stringify({
  schema: "korekyc.native-zlib/v1", libraryVersion: "1.3.2", customBuild: true,
  source: "https://zlib.net/fossils/zlib-1.3.2.tar.gz", sourceSha256: hash("/native/zlib.tar.gz"),
  patchCommit: "df84af25dc1942490e1d1c899a07619152a46148", patchSha256: hash("/native/gzwrite-fix.patch"),
  nodeSource: "https://nodejs.org/dist/v22.23.2/node-v22.23.2.tar.xz", nodeSourceSha256: hash("/native/node.tar.xz"),
  libraryPath: process.env.LIBRARY_PATH.replace("/runtime-root", ""), librarySha256: hash(process.env.LIBRARY_PATH),
  nodeSha256: hash("/runtime-root/usr/local/bin/node"), regressionSha256: hash("/runtime-root/usr/local/bin/korekyc-zlib-check"),
  baselineStalledWriteExit: 42, patchedRegression: "PASS", upstreamTests: "PASS",
  systemPackageMetadata: "BASE_IMAGE_RECORD_RETAINED_LIBRARY_REPLACED", sharpZlibNgModified: false
}, null, 2));'