# Write-up_GlacierCTF 2025 Web Glacier Profiles

## 1. Big Picture

This web challenge is about:
- A hidden debug feature that runs `phpinfo()`.
- A PHP profiler (SPX) that is left enabled on the live site.
- Using profiler logs as a **side channel** to slowly recover a secret password.

You don’t need any advanced tricks. You just:
1. Turn on the debug action.
2. Grab the SPX key from `phpinfo()`.
3. Use SPX reports to see how many characters of your guess match the real secret.
4. Build the secret one character at a time, then log in and get the flag.

---

## 2. Discovering the Debug Feature and SPX

1. Send a POST request with `action=dbg` to the main page:
   ```bash
   curl -sd 'action=dbg' https://TARGET/
   ```
2. The response shows a `phpinfo()` page (PHP configuration).
3. Search for “SPX” on that page. You will see:
   - The SPX profiler is enabled for all requests.
   - It shows an HTTP key, e.g.:
     ```text
     spx.http_key = FkJgFrcdDB258gfu
     ```
4. This key lets you access SPX’s web API and download profiling reports for your requests.

**Idea:** Every time you send a request, SPX records what functions run and how many times. That’s the side channel we will use.

---

## 3. Understanding the Vulnerability

Inside the app there is a secret password file: `/rcon.pw`.
- It is 32 characters long.
- It uses `[A-Za-z0-9]` (letters and digits).

When you log in:
- The server reads `/rcon.pw`.
- It compares your input and the real password **character by character** in a loop.
- For each character, it calls something like `check_char(real[i], guess[i])`.

SPX logs these function calls.

**Key leak:**  
If your guess is wrong at character 5:
- The code will call `check_char` 5 times, then stop.
- The SPX report will show 5 successful `check_char` calls before the loop stops.
- So the number of `check_char` calls tells you how many characters you got right from the start (the prefix length).

---

## 4. Step‑by‑Step Exploit

### Step 1 – Get the SPX key

From `phpinfo()`:
- Look for `spx.http_key`, e.g. `FkJgFrcdDB258gfu`.

---

### Step 2 – List SPX reports

Use the key to query SPX:

```http
GET /?SPX_KEY=<key>&SPX_UI_URI=/data/reports/metadata
```

This returns a JSON list of profiling reports for past requests.

---

### Step 3 – Send a marked login request

To match a specific report to a specific guess, add a marker in the URL:

```http
POST /?m=test1 HTTP/1.1
Host: TARGET
Content-Type: application/x-www-form-urlencoded

action=login&rcon=AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA
```

- `m=test1` is just a marker so you can find this request in the reports.
- `rcon=` is your current password guess.

---

### Step 4 – Find and download the matching report

1. Call the metadata endpoint again:
   ```http
   GET /?SPX_KEY=<key>&SPX_UI_URI=/data/reports/metadata
   ```
2. Look for the report where `http_request_uri` contains your marker (e.g. `?m=test1`).
3. Take its report key and download that report:
   ```http
   GET /?SPX_KEY=<key>&SPX_UI_URI=/data/reports/get/<report-key>
   ```

The downloaded data (often gzipped JSON) describes all function calls in that request.

---

### Step 5 – Count `check_char` calls

Inside the report:
- Find entries related to the password comparison function (e.g. `check_char`).
- Count how many times it was called with a “success” flag (often `start flag = 1` or similar).

That count tells you:
- `number_of_successful_calls = correct_prefix_length + 1`  
  (The exact off‑by‑one depends on the implementation, but the idea is the same: more calls = more correct characters).

---

### Step 6 – Recover the password one character at a time

For each position `i` from 0 to 30:

1. For this position, try each possible character `[A-Za-z0-9]`.
2. Build a guess:
   - Use the correct prefix you’ve already found for positions `< i`.
   - Use the current test character at position `i`.
   - Fill the rest with junk (like `#`) so the length is still 32.
3. Send a login request with that guess, with a unique marker.
4. Download the corresponding SPX report.
5. Count the `check_char` calls:
   - The correct character will give you **one more** successful `check_char` than the wrong ones.
6. Fix that character and move to the next position.

For the last character (position 31):
- You can just try candidates and see when the app actually logs you in (e.g. shows the admin panel) instead of checking reports.

---

## 5. Final Results

- Recovered secret `/rcon.pw`:
  ```text
  hk9VOZE24RsamgD7xzXmKq8DOVA7jFA3
  ```
- After logging in with that value, you get the flag:
  ```text
  gctf{Y0u_C4n_Als0_S!d3Ch4nN3l_PhP_O_o_axNGgpno5ycGw85}
  ```

---

## 6. Lessons Learned

- Don’t leave debug endpoints like `phpinfo()` enabled in production.
- Profilers (like SPX) must be protected or disabled; otherwise they leak internal behavior.
- Side channels aren’t only about timing – any detailed log (like profiler traces) that depends on secret data can leak that secret if you’re not careful.
