@external("env", "import_kv_get")
declare function storageGet(pointer: i32, length: i32): i32;
@external("env", "import_kv_put")
declare function storagePut(key: i32, keyLength: i32, value: i32, valueLength: i32): void;
@external("env", "import_return")
declare function returnBytes(pointer: i32, length: i32): void;
@external("env", "import_log")
declare function logBytes(pointer: i32, length: i32): void;

function readText(pointer: i32, maximum: i32 = 1024): string {
  const length = load<i32>(pointer);
  assert(length >= 0 && length <= maximum, "invalid_length");
  return String.UTF8.decodeUnsafe(pointer + 4, length, true);
}

function readStorage(key: string): string {
  const bytes = String.UTF8.encode(key);
  const pointer = storageGet(changetype<i32>(bytes), bytes.byteLength);
  if (load<i32>(pointer) == -1) return "";
  return readText(pointer);
}

function writeStorage(key: string, value: string): void {
  const keyBytes = String.UTF8.encode(key);
  const valueBytes = String.UTF8.encode(value);
  storagePut(changetype<i32>(keyBytes), keyBytes.byteLength,
    changetype<i32>(valueBytes), valueBytes.byteLength);
}

function reply(value: string): void {
  const bytes = String.UTF8.encode(value);
  returnBytes(changetype<i32>(bytes), bytes.byteLength);
}

function selfOnly(): void {
  const length = load<i32>(4000);
  assert(length == 48 && load<i32>(4100) == length && load<i32>(3100) == length,
    "invalid_identity");
  for (let offset = 0; offset < length; offset++) {
    const current = load<u8>(4004 + offset);
    assert(current == load<u8>(4104 + offset) && current == load<u8>(3104 + offset),
      "unauthorized");
  }
  assert(readText(5100, 40) == "0" || load<i32>(5100) == 0, "attached_value_rejected");
}

function decimal(value: string): void {
  assert(value.length > 0 && value.length <= 20, "invalid_decimal");
  assert(value.charCodeAt(0) >= 49 && value.charCodeAt(0) <= 57, "invalid_decimal");
  for (let offset = 1; offset < value.length; offset++) {
    assert(value.charCodeAt(offset) >= 48 && value.charCodeAt(offset) <= 57, "invalid_decimal");
  }
  assert(value.length < 20 || value <= "18446744073709551615", "integer_overflow");
}

function hash(value: string): void {
  assert(value.length == 66 && value.startsWith("0x"), "invalid_hash");
  for (let offset = 2; offset < value.length; offset++) {
    const character = value.charCodeAt(offset);
    assert((character >= 48 && character <= 57) || (character >= 97 && character <= 102),
      "invalid_hash");
  }
}

function uuid(value: string): void {
  assert(value.length == 36, "invalid_uuid");
  for (let offset = 0; offset < value.length; offset++) {
    const character = value.charCodeAt(offset);
    if (offset == 8 || offset == 13 || offset == 18 || offset == 23) {
      assert(character == 45, "invalid_uuid");
    } else {
      assert((character >= 48 && character <= 57) || (character >= 97 && character <= 102),
        "invalid_uuid");
    }
  }
}

export function configure(chainPointer: i32, genesisPointer: i32): void {
  selfOnly();
  const chain = readText(chainPointer, 20);
  const genesis = readText(genesisPointer, 66);
  decimal(chain);
  hash(genesis);
  const identity = chain + "|" + genesis;
  const existing = readStorage("identity");
  assert(existing == "" || existing == identity, "identity_immutable");
  if (existing == "") writeStorage("identity", identity);
  reply("CONFIGURED");
}

export function submit(recordPointer: i32): void {
  selfOnly();
  const record = readText(recordPointer, 512);
  const fields = record.split("|");
  assert(fields.length == 8, "invalid_record");
  decimal(fields[0]);
  hash(fields[1]);
  decimal(fields[2]);
  hash(fields[3]);
  hash(fields[4]);
  hash(fields[5]);
  uuid(fields[6]);
  uuid(fields[7]);
  assert(readStorage("identity") == fields[0] + "|" + fields[1], "identity_mismatch");
  const key = "checkpoint:" + fields[2];
  const existing = readStorage(key);
  if (existing != "") {
    assert(existing == record, "checkpoint_conflict");
    reply("ALREADY_RECORDED_ATTESTATION");
    return;
  }
  const latestHeight = readStorage("height");
  assert(latestHeight == "" || fields[2].length > latestHeight.length ||
    (fields[2].length == latestHeight.length && fields[2] > latestHeight), "height_regression");
  writeStorage(key, record);
  writeStorage("height", fields[2]);
  writeStorage("latest", record);
  const event = String.UTF8.encode("{\"eventType\":\"korechain.checkpoint.attested\",\"correlationId\":\"" +
    fields[6] + "\",\"causationId\":\"" + fields[7] + "\",\"consensusVerified\":false}");
  logBytes(changetype<i32>(event), event.byteLength);
  reply("RECORDED_ATTESTATION");
}

export function latest(): void {
  reply(readStorage("latest"));
}

export function get(heightPointer: i32): void {
  const height = readText(heightPointer, 20);
  decimal(height);
  reply(readStorage("checkpoint:" + height));
}