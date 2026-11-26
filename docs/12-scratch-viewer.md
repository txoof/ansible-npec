# 12. The scratch viewer

One web page on the controller shows the pictures and notes that agents make for the user:
`http://testpi-02:8001/`. It serves `/home/pi/scratch` on `testpi-02`, and only there.

- **One viewer, for every agent.** Agents put files in a folder of `~/scratch` named after their
  task or branch, for example `~/scratch/76-bands/`, and link them as
  `http://testpi-02:8001/76-bands/after-map.png`. No agent starts a viewer of its own.
- **The front page** lists the folders, newest first, with how many images each holds. A folder's
  page, `/<folder>/`, shows its images, its `.mp4` and `.webm` videos as players, and its `.txt`, `.json`, `.md` and `.csv` notes, and reloads
  by itself when a file in that folder changes.
- **Markdown notes are shown formatted.** A link to a `.md` file, such as
  `http://testpi-02:8001/76-bands/notes.md`, opens it as a page: headings, lists, task lists, tables,
  code blocks, links, images, bold and italic. In a folder's page a `.md` note is shown formatted
  too. Add `?raw=1` to a link for the plain text. Relative links and images in a note (`![](map.png)`)
  point at files next to it. Raw HTML in a note is shown as text, and links other than http, https
  and mailto are dropped. The renderer is in `imgview.py` itself (standard library only).
- **The service** is `imgview.service`, from `roles/imgview`: `files/imgview.py` (Python standard
  library only) installed in `/usr/local/lib/imgview`, running as `pi`, started at boot and again
  after a failure.

Install or update it, on the controller only (`AGENTS.md`, *On the controller*):

```bash
make imgview
```

Check it: `systemctl status imgview` and `curl -s -o /dev/null -w '%{http_code}\n' http://testpi-02:8001/`.
