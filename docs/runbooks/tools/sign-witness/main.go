// sign-witness — sovereign quorum / witness Ed25519 signer as a single .exe.
//
// Each witness runs their own copy (e.g. SIGN-brett.exe). The signer id is
// taken from argv[1] if present, else from the exe filename (SIGN-<id>.exe).
//
// Flow (zero local tooling — no Python, no az, no Node):
//  1. Microsoft Entra device-code sign-in (browser -> microsoft.com/devicelogin)
//  2. GET the signer's Ed25519 seed from Key Vault secret
//     `sovereign-signing-key-<signer>` (data-plane RBAC on koreconfigsa)
//  3. Verify the seed derives the public key published in authorizedSigners
//  4. Sign the canonical payload (compact sorted JSON, ensure_ascii — byte
//     identical to Scripts/sovereign_sign_quorum.py)
//  5. Append the signature into WITNESS_DECISION_LOG.json and write
//     signer/<signer>.sig.json for collation
//
// The private key never leaves memory and is never printed.
package main

import (
	"bytes"
	"crypto/ed25519"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/url"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"time"
)

const (
	tenantID      = "c44685be-fd01-4433-a3b6-c46d3e11b82c" // korenet.cloud
	defaultClient = "3679f8e7-237a-4dff-bdf5-f0b8add3706b" // korenet-witness-signer public client (device-code, KV user_impersonation consented)
	vaultName     = "koreconfigsa"
	vaultScope    = "https://vault.azure.net/.default"
	vaultBaseURL  = "https://koreconfigsa.vault.azure.net"
	requestFile   = "WITNESS_DECISION_LOG.json"
)

func die(format string, a ...any) {
	fmt.Fprintf(os.Stderr, "ERROR: "+format+"\n", a...)
	os.Exit(2)
}

// ---------- canonical JSON (Python json.dumps sort_keys compact ensure_ascii) ----------

func escapeString(s string) string {
	var b strings.Builder
	b.WriteByte('"')
	for _, r := range s {
		switch r {
		case '"', '\\':
			b.WriteByte('\\')
			b.WriteRune(r)
		case '\b':
			b.WriteString(`\b`)
		case '\t':
			b.WriteString(`\t`)
		case '\n':
			b.WriteString(`\n`)
		case '\f':
			b.WriteString(`\f`)
		case '\r':
			b.WriteString(`\r`)
		default:
			if r < 0x20 {
				fmt.Fprintf(&b, `\u%04x`, r)
			} else if r > 0x7e {
				if r <= 0xffff {
					fmt.Fprintf(&b, `\u%04x`, r)
				} else {
					r -= 0x10000
					fmt.Fprintf(&b, `\u%04x\u%04x`, 0xd800+(r>>10), 0xdc00+(r&0x3ff))
				}
			} else {
				b.WriteRune(r)
			}
		}
	}
	b.WriteByte('"')
	return b.String()
}

func canonicalize(v any) string {
	switch t := v.(type) {
	case nil:
		return "null"
	case bool:
		if t {
			return "true"
		}
		return "false"
	case json.Number:
		return t.String()
	case string:
		return escapeString(t)
	case []any:
		parts := make([]string, len(t))
		for i, e := range t {
			parts[i] = canonicalize(e)
		}
		return "[" + strings.Join(parts, ",") + "]"
	case map[string]any:
		keys := make([]string, 0, len(t))
		for k := range t {
			keys = append(keys, k)
		}
		sort.Strings(keys)
		parts := make([]string, 0, len(t))
		for _, k := range keys {
			parts = append(parts, escapeString(k)+":"+canonicalize(t[k]))
		}
		return "{" + strings.Join(parts, ",") + "}"
	default:
		die("cannot canonicalize %T", v)
		return ""
	}
}

// ---------- Entra device-code flow ----------

func httpPostForm(endpoint string, form url.Values) map[string]any {
	resp, err := http.PostForm(endpoint, form)
	if err != nil {
		die("HTTP POST %s failed: %v", endpoint, err)
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	var out map[string]any
	if err := json.Unmarshal(body, &out); err != nil {
		die("bad JSON from %s: %v", endpoint, err)
	}
	return out
}

func deviceCodeAuth(clientID string) string {
	dc := httpPostForm(
		fmt.Sprintf("https://login.microsoftonline.com/%s/oauth2/v2.0/devicecode", tenantID),
		url.Values{"client_id": {clientID}, "scope": {vaultScope}},
	)
	userCode, _ := dc["user_code"].(string)
	deviceCode, _ := dc["device_code"].(string)
	verifyURI, _ := dc["verification_uri"].(string)
	if deviceCode == "" || userCode == "" {
		die("device-code request failed: %v", dc)
	}
	fmt.Println()
	fmt.Println("  ================================================================")
	fmt.Println("   MICROSOFT 365 SIGN-IN REQUIRED")
	fmt.Println("  ================================================================")
	fmt.Printf("   1. Open:  %s\n", verifyURI)
	fmt.Printf("   2. Enter: %s\n", userCode)
	fmt.Println("   3. Sign in with your @korenet.cloud account")
	fmt.Println("  ================================================================")
	fmt.Println("  Waiting for you to complete sign-in...")
	fmt.Println()

	interval := 5.0
	if v, ok := dc["interval"].(float64); ok {
		interval = v
	}
	tokenURL := fmt.Sprintf("https://login.microsoftonline.com/%s/oauth2/v2.0/token", tenantID)
	deadline := time.Now().Add(15 * time.Minute)
	for time.Now().Before(deadline) {
		time.Sleep(time.Duration(interval) * time.Second)
		tok := httpPostForm(tokenURL, url.Values{
			"grant_type":  {"urn:ietf:params:oauth:grant-type:device_code"},
			"client_id":   {clientID},
			"device_code": {deviceCode},
		})
		if at, ok := tok["access_token"].(string); ok && at != "" {
			fmt.Println("  Signed in.")
			return at
		}
		errDesc, _ := tok["error"].(string)
		switch errDesc {
		case "authorization_pending":
			continue
		case "slow_down":
			interval += 5
			continue
		default:
			die("token request failed: %v — %v", errDesc, tok["error_description"])
		}
	}
	die("device-code sign-in timed out")
	return ""
}

// ---------- Key Vault ----------

func fetchSeed(signer, token string) []byte {
	secretName := "sovereign-signing-key-" + signer
	reqURL := fmt.Sprintf("%s/secrets/%s?api-version=7.4", vaultBaseURL, secretName)
	req, _ := http.NewRequest("GET", reqURL, nil)
	req.Header.Set("Authorization", "Bearer "+token)
	resp, err := http.DefaultClient.Do(req)
	if err != nil {
		die("Key Vault GET failed: %v", err)
	}
	defer resp.Body.Close()
	body, _ := io.ReadAll(resp.Body)
	if resp.StatusCode != 200 {
		die("Key Vault GET %s -> HTTP %d: %s\n(need 'Key Vault Secrets User' or get-permission on %s)",
			secretName, resp.StatusCode, string(body), secretName)
	}
	var doc map[string]any
	if err := json.Unmarshal(body, &doc); err != nil {
		die("bad secret JSON: %v", err)
	}
	val, _ := doc["value"].(string)
	seed, err := base64.StdEncoding.DecodeString(strings.TrimSpace(val))
	if err != nil || len(seed) != 32 {
		die("secret is not a 32-byte base64 Ed25519 seed")
	}
	return seed
}

// ---------- main ----------

// parseArgs returns (signerID, requestPath, keyfilePath). Positional args: the
// first .json path is the request document; any other positional is the signer
// id. Flags: --request <path>, --keyfile <path> (local seed file; skips the
// Entra/Key Vault fetch entirely).
func parseArgs(exeDir string) (string, string, string) {
	signer := ""
	reqPath := ""
	keyfile := ""
	args := os.Args[1:]
	for i := 0; i < len(args); i++ {
		a := args[i]
		switch {
		case a == "--request" || a == "-r":
			if i+1 >= len(args) {
				die("--request requires a path")
			}
			i++
			reqPath = args[i]
		case a == "--keyfile" || a == "-k":
			if i+1 >= len(args) {
				die("--keyfile requires a path")
			}
			i++
			keyfile = args[i]
		case a == "--help" || a == "-h":
			fmt.Println("usage: SIGN-<id>.exe [signerId] [<document>.json] [--request <path>] [--keyfile <path>]")
			os.Exit(0)
		case strings.HasPrefix(a, "-"):
			die("unknown flag: %s", a)
		case strings.HasSuffix(strings.ToLower(a), ".json"):
			reqPath = a
		case signer == "":
			signer = strings.ToLower(strings.TrimSpace(a))
		default:
			die("unexpected extra argument: %s", a)
		}
	}
	if signer == "" {
		base := filepath.Base(os.Args[0])
		base = strings.TrimSuffix(base, filepath.Ext(base))
		base = strings.ToLower(base)
		if strings.HasPrefix(base, "sign-") {
			signer = strings.TrimPrefix(base, "sign-")
		}
	}
	if signer == "" {
		die("cannot determine signer id — name the exe SIGN-<id>.exe or pass it as an argument")
	}
	if reqPath == "" {
		reqPath = filepath.Join(exeDir, requestFile)
	}
	return signer, reqPath, keyfile
}

func main() {
	exePath, _ := os.Executable()
	exeDir := filepath.Dir(exePath)
	if cwd, err := os.Getwd(); err == nil {
		if _, err := os.Stat(filepath.Join(cwd, requestFile)); err == nil {
			exeDir = cwd
		}
	}
	signer, reqPath, keyfile := parseArgs(exeDir)
	if len(signer) < 2 {
		die("invalid signer id")
	}
	if !filepath.IsAbs(reqPath) {
		if _, err := os.Stat(reqPath); err != nil {
			// try resolving relative to the exe dir
			alt := filepath.Join(exeDir, reqPath)
			if _, err2 := os.Stat(alt); err2 == nil {
				reqPath = alt
			}
		}
	}
	raw, err := os.ReadFile(reqPath)
	if err != nil {
		die("cannot read %s — run this exe next to %s", reqPath, requestFile)
	}
	dec := json.NewDecoder(bytes.NewReader(raw))
	dec.UseNumber()
	var doc map[string]any
	if err := dec.Decode(&doc); err != nil {
		die("request file is not valid JSON: %v", err)
	}

	signers, _ := doc["authorizedSigners"].([]any)
	var myPub string
	for _, s := range signers {
		m, _ := s.(map[string]any)
		if m["signerId"] == signer {
			myPub, _ = m["publicKey"].(string)
		}
	}
	if myPub == "" {
		die("'%s' is not a registered signer in %s", signer, requestFile)
	}

	clientID := os.Getenv("KORE_SIGNER_CLIENT_ID")
	if clientID == "" {
		clientID = defaultClient
	}

	fmt.Printf("Witness signer: %s\n", signer)
	fmt.Printf("Document      : %s\n", reqPath)

	var seed []byte
	switch {
	case keyfile != "":
		// Local seed file — brett/corne hold July-issued .key files; skips
		// Entra sign-in and Key Vault entirely.
		kb, err := os.ReadFile(keyfile)
		if err != nil {
			die("cannot read keyfile %s: %v", keyfile, err)
		}
		content := strings.TrimSpace(string(kb))
		// .key files are written as raw base64 OR JSON {"privateKeyB64": "..."}
		if strings.HasPrefix(content, "{") {
			var kd map[string]any
			if json.Unmarshal([]byte(content), &kd) == nil {
				for _, k := range []string{"privateKeyB64", "seedB64", "seed", "privateKey"} {
					if v, ok := kd[k].(string); ok {
						content = v
						break
					}
				}
			}
		}
		seed, err = base64.StdEncoding.DecodeString(content)
		if err != nil || len(seed) != 32 {
			die("keyfile is not a 32-byte base64 Ed25519 seed")
		}
		fmt.Println("  Key source  : local keyfile")
	default:
		token := deviceCodeAuth(clientID)
		seed = fetchSeed(signer, token)
		fmt.Println("  Key source  : Key Vault")
	}

	priv := ed25519.NewKeyFromSeed(seed)
	derivedPub := base64.StdEncoding.EncodeToString(priv.Public().(ed25519.PublicKey))
	if derivedPub != myPub {
		die("private key does not match the public key published for '%s' — refusing", signer)
	}

	fields, _ := doc["canonicalPayloadFields"].([]any)
	payload := map[string]any{}
	for _, f := range fields {
		name, _ := f.(string)
		v, ok := doc[name]
		if !ok {
			die("canonical payload field missing: %s", name)
		}
		payload[name] = v
	}
	message := []byte(canonicalize(payload))
	sig := ed25519.Sign(priv, message)
	sigB64 := base64.StdEncoding.EncodeToString(sig)
	signedUtc := time.Now().UTC().Format("2006-01-02T15:04:05.000000Z")

	// append to the log
	existing, _ := doc["signatures"].([]any)
	out := make([]any, 0, len(existing)+1)
	for _, s := range existing {
		m, _ := s.(map[string]any)
		if m["signerId"] != signer {
			out = append(out, s)
		}
	}
	entry := map[string]any{"signerId": signer, "signatureB64": sigB64, "signedUtc": signedUtc}
	out = append(out, entry)
	doc["signatures"] = out

	var qsize float64
	if qp, ok := doc["quorumPolicy"].(map[string]any); ok {
		if q, ok := qp["quorumSize"].(json.Number); ok {
			qsize, _ = q.Float64()
		}
	}
	doc["currentState"] = map[string]any{
		"signaturesPresent":  len(out),
		"signaturesRequired": qsize,
		"quorumObtained":     float64(len(out)) >= qsize,
	}
	doc["registeredUpdatedUtc"] = signedUtc
	pretty, _ := json.MarshalIndent(doc, "", "  ")
	if err := os.WriteFile(reqPath, append(pretty, '\n'), 0o644); err != nil {
		die("failed writing %s: %v", reqPath, err)
	}

	sigDir := filepath.Join(filepath.Dir(reqPath), "signer")
	os.MkdirAll(sigDir, 0o755)
	sigPath := filepath.Join(sigDir, signer+".sig.json")
	sigPretty, _ := json.MarshalIndent(entry, "", "  ")
	if err := os.WriteFile(sigPath, append(sigPretty, '\n'), 0o644); err != nil {
		die("failed writing sig file: %v", err)
	}

	fmt.Println()
	fmt.Println("  ================================================================")
	fmt.Println("   SIGNED")
	fmt.Println("  ================================================================")
	fmt.Printf("   signer    : %s\n", signer)
	fmt.Printf("   signedUtc : %s\n", signedUtc)
	fmt.Printf("   sig file  : %s\n", sigPath)
	fmt.Printf("   log updated: %s (%d/%d signatures)\n", reqPath, len(out), int(qsize))
	fmt.Println("  ================================================================")
	fmt.Println("  Send the .sig.json (or the updated WITNESS_DECISION_LOG.json)")
	fmt.Println("  back to the operations team for collation + verification.")
	fmt.Println()
	fmt.Println("  Press Enter to close.")
	fmt.Scanln()
}
