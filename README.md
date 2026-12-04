# Intro

keepass-fs-hook is an application which
extracts secrets on the filesystem after KeePassXC unlocks a kdbx file
and removes the extracted files when the kdbx file is locked.

One can use it for extracting files containing credentials (like kube config)
on the file system only while the kdbx file is unlocked.


# How it works

keepass-fs-hook is a python application using the [keepassxc-browser-api](https://github.com/mietzen/keepassxc-browser-api)
(KeePassXC browser protocol over a unix socket) for interacting with the paired kdbx databases.

The application can be started as a linux systemd service in the user space. This way
when the user unlocks/locks a database the app will act accordingly to its configuration.


# CLI commands

All commands accept `--config <path>` (default: `$XDG_CONFIG_HOME/keepass-fs-hook/config.toml`).

- `keepass-fs-hook run` - run the service loop (used by the systemd unit)
- `keepass-fs-hook pair` - pair all configured databases with KeePassXC
- `keepass-fs-hook list-items <name>` - if the database is unlocked and the active tab in
  KeePassXC, print all its entries as `group/sub-group/item-name` (entries without a URL
  are skipped - the protocol cannot read them)
- `keepass-fs-hook list-item-entries <name> <item-path>` - print the available field names
  of one entry (`password` plus attribute keys) - names only, no contents


# Requirements

- KeePassXC >= 2.8.0 with browser integration enabled
- KeePassXC Settings -> Browser Integration -> "Allow limited access to all entries in
  connected databases (ignores site access restrictions)" enabled - otherwise
  get-database-entries fails with error code 19 and no titles can be resolved
- KeePassXC Settings -> Browser Integration -> "Return advanced string fields which start
  with 'KPH: '" enabled, and additional attributes named with the `KPH: ` prefix (note the
  space after the colon), e.g. `KPH: kubeconfig`. Only then are they returned by
  get-logins in `stringFields` and usable as `field`. To extract the Notes field, create
  an attribute literally named `KPH: Notes` and use that as `field`.
- each configured entry must have a URL set (see Configuration)
- pair each configured database once with `keepass-fs-hook pair` (approve the association
  in the KeePassXC window while the database is the active tab); pairing keys are stored
  as `browser-api.json` and the kdbx -> hash mapping as `databases.json` in the
  keepass-fs-hook config directory


# Configuration

The configuration of keepass-fs-hook is a list of databases (TOML), each with its own
list of items to extract. Grouping the items under a `[[database]]` avoids repeating
the same kdbx path for every item.

Each database is described as:

- name of the database (unique; used by the CLI commands to reference the database)
- path to the kdbx file

Each item of a database is described as:

- name of the item (human-readable label, unique within the database)
- uuid of the database entry (in KeePassXC: right-click the entry -> Properties -> UUID)
- name of the entry field to extract: `password` or an additional attribute key (see Requirements)
- path where to write the extracted secret

Example:

```toml
[[database]]
name = "work"
kdbx = "/home/user/secrets.kdbx"

  [[database.item]]
  name = "prod-kubeconfig"
  uuid = "9f2b1c40-1111-4a2b-8c3d-0123456789ab"
  field = "KPH: kubeconfig" # or "password" or another attribute key
  target = "/home/user/.kube/config"

  [[database.item]]
  name = "staging-kubeconfig"
  uuid = "9f2b1c40-2222-4a2b-8c3d-0123456789ab"
  field = "password"
  target = "/home/user/.kube/staging-config"

[[database]]
name = "personal"
kdbx = "/home/user/personal.kdbx"

  [[database.item]]
  name = "wifi-router"
  uuid = "9f2b1c40-3333-4a2b-8c3d-0123456789ab"
  field = "password"
  target = "/home/user/.wifi-password"
```

Note: the KeePassXC browser protocol cannot fetch binary attachments of an entry,
only its text fields. Therefore keepass-fs-hook extracts entry fields only.

Items are matched by entry uuid, so titles and group paths do not need to be unique.
The entry must still have a URL set - a dummy URL like `keepass-fs-hook://prod-kubeconfig`
is fine - because the browser protocol reads entry fields via get-logins, which matches
entries by URL.


# Lock/unlock detection

KeePassXC broadcasts `database-locked` / `database-unlocked` messages to all connected
clients whenever any open database changes state. The broadcast does not identify which
database changed, so keepass-fs-hook resolves the state of each configured database itself
via `test-associate` with that database's association key: success means unlocked,
failure means locked or closed. The broadcasts are used as triggers, a slow poll is the
backstop.

Several configured kdbx files may be open at the same time. Locking one database only
removes the target files of the items belonging to that database.

Each database is paired once (the association is approved in the KeePassXC GUI);
the pairing keys are stored as `browser-api.json` and the kdbx path -> database hash
mapping as `databases.json`, both in the keepass-fs-hook config directory next to
`config.toml` (e.g. `~/.config/keepass-fs-hook/`, 0600 permissions). The mapping is
keyed by database hash, so editing the association id in the KeePassXC dialog does
not break it.


# Running as a systemd user service

```sh
uv tool install .
mkdir -p ~/.config/systemd/user
cp systemd/keepass-fs-hook.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now keepass-fs-hook
```


# File handling

- extracted files are written atomically with 0600 permissions
- on service start, stale files left over from a previous unclean shutdown are removed
- when the database of an item gets locked, only that item's target file is removed
- the service regularly polls the lock state of each configured database instead of
  relying only on the unix socket broadcasts; if a database is locked (or its state
  cannot be determined, e.g. KeePassXC was killed), all extracted files of that
  database are deleted
