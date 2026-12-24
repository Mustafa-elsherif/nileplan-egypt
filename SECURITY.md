# Security

Report a problem privately through **Security → Report a vulnerability** on this repository. Please do not open a
public issue. You will hear back within a week.

What is in place:

* **Farmers.** The measurement sees single fields; what is published does not. The smallest unit is a square kilometre,
  the hand-read squares carry no place, and neither the command line nor the assistant server can look a field up. A way
  to work back to a field from the published files counts as a vulnerability.
* **The page** is static, keeps nothing and asks no other site for anything. Its content policy allows only its own files
  and no inline code.
* **Downloads** come over HTTPS from three fixed hosts (Element 84's catalogue of Copernicus pictures, NASA POWER, and the
  public store that holds the pictures). They are read as numbers and never executed.
* **The assistant server** speaks over standard input and output, opens no port, writes nothing, and bounds what it takes.
* **The weekly bulletin** is the only workflow that may write to the repository. It runs on a schedule and never on a pull
  request, reads no text from outside, and refuses to publish numbers beyond what weather allows.
* **Supply chain.** Workflow actions are pinned to commits, tokens are read-only everywhere else, and dependencies are
  scanned weekly.
