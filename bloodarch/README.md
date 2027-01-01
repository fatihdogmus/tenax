# BloodArch

Rules about the structure of a [Blood](https://github.com/anomalyco/blood) project, checked by an ordinary test, like
[ArchUnit](https://www.archunit.org) for Java.

Blood refuses a package that uses another one without listing it in its `package.blood`. BloodArch checks what Blood does not:
which packages may use each other, which names only some code may use, and dependencies that nothing uses.

## Use

Add the package to `test_deps`, and write a test:

```blood
test "the architecture holds" {
    provide { std.sys.Host } {
        let source = bloodarch.Source { std_names: ["std.sys.Net"] }
        let found = try {
            let project = bloodarch.read_project(source)?
            let problems = bloodarch.uses_only_allowed(project, [
                bloodarch.Allowed { package: "web", uses: [] },
                bloodarch.Allowed { package: "stock", uses: ["disk"] },
                bloodarch.Allowed { package: "disk", uses: [] },
            ])
            problems.append_move(bloodarch.matches_manifests(project))
            problems.append_move(bloodarch.has_no_circles(project))
            problems.append_move(bloodarch.used_only_by(project, [
                bloodarch.Limit { names: ["stock/fake"], users: ["disk", "web/forms"] },
                bloodarch.Limit { names: ["std.sys.Net"], users: ["web/forms"] },
            ]))
            bloodarch.text_of(problems)
        } catch { bloodarch.Unreadable { reason } => reason }
        std.test.assert_msg(found.is_empty(), found)
    }
}
```

The `try` catches `Unreadable` so that its reason, not the error kind that Blood prints, is the failure text.
A `Source` has `root` (default `"."`), `store` (passed to `blood` as `--db` when set), and `std_names` (std names that
rules may use). `provide { std.sys.Host }` supplies what `read_project` needs.

A failure names both sides and its place; for a use, the line is where the using definition starts, not where the
use is:

```
web.forms.form uses stock.item, but web may not use stock (src/web/forms/form.blood:1)
these packages use each other in a circle: disk, web, stock (disk.write uses web.forms.form in src/disk/write.blood:3, web.page uses stock.item in src/web/page.blood:1, stock.fake.item uses disk.write in src/stock/fake/item.blood:2)
the package.blood of web lists disk in deps, but only its tests use it (src/web/package.blood)
web.page uses stock.fake.item, which only disk, web/forms may use (src/web/page.blood:1)
```

## Rules

Each rule returns `Vec<Problem>`. A `Problem` has `text` and `at`, a list of places; `text_of(problems)` joins them,
one per line, with `at` in parentheses. An empty list means that the rule holds.

| Rule | What it reports |
|---|---|
| `uses_only_allowed(project, allowed)` | A use between packages that the list does not allow, a package with no entry, or an allowed use that nothing uses |
| `matches_manifests(project)` | A used package that `deps` or `test_deps` does not list, or a listed package that shipped code or tests do not use |
| `has_no_circles(project)` | Packages that use each other, directly or through others. Folders of one package may |
| `has_no_folder_circles(project, packages)` | The same for folders of the named packages |
| `declares_ffi_only_in(project, names)` | A package that declares `ffi` in its `package.blood`, but is not named |
| `used_only_by(project, limits)` | A use of a limited name by code outside its `users` |
| `never_uses(project, from, to)` | A use from `from` into `to` |
| `never_reaches(project, from, to)` | A way from `from` to `to`, directly or through other definitions |

For `used_only_by`, `never_uses` and `never_reaches`, each name is checked on its own: a definition that matches
one of the names may use that name, but another name in the same `Limit` or in `to` does not allow it.

- `uses_only_allowed` needs an entry for every package of the workspace, and several entries for one package count
  together. A package's uses of itself and of Blood's std are never reported, so the list does not name them.
- `matches_manifests` compares shipped code with `deps` and tests with `deps` and `test_deps`. A shipped use must be
  in `deps`, a test use in `deps` or `test_deps`, every `deps` entry must be used by shipped code (if only tests use
  it, that is reported), and every `test_deps` entry must be used by tests. A missing package is reported once for each
  pair of packages, with one of its uses in `at`; if shipped code and tests both need it, only the shipped use is
  reported, because listing it in `deps` covers both. The text names only the packages, as in
  `the package.blood of web does not list stock in deps, but web uses it`.
- `has_no_circles` and `has_no_folder_circles` report each circle once, and every use that is part of a circle is part
  of a reported one.
- `used_only_by` takes `Limit { names, users }`, saying that only code matching `users` may use `names`. An empty
  `users` means nothing may use it.
- `never_uses` reports a use into `to`, and `never_reaches` also follows a way through other definitions; a way that
  would go on through judged code in `from` is reported at that code instead. For `never_reaches`, the text names the
  first definition, target and first step, and `at` holds the whole way as
  `web.page uses stock.item in src/web/page.blood:1`.

## Names

A rule names a package (`web`), a folder (`web/forms`), a file (`web/forms/form.blood`), a definition
(`stock.fake_item`), everything below a dotted name (`stock.Item` covers `stock.Item.count`), or a beginning with a star
(`web/page*`, `stock.fa*`). A package from elsewhere has the name that `package.lock` gives it. A package and a namespace
can have the same name; the name then means both.

`uses_only_allowed`, `declares_ffi_only_in` and `has_no_folder_circles` take package names only. The names in a `Limit`
and in `never_uses` and `never_reaches` can be any form above. A rule about a name that does not exist reports that too,
so a typing mistake or a renamed file cannot switch it off without notice. To name something from Blood's std, also list
it in `Source.std_names`; a rule reports a `std.` name that is not there, and `read_project` fails if `std_names` lists a
name that Blood's std does not have.

For packages from elsewhere, `uses_only_allowed` does not need entries and checks their own uses only when the list
names them, and `matches_manifests` checks only workspace packages. `used_only_by` does not judge uses from them.

## Tests

Rules judge shipped code and ignore tests. Pass `tests_of(project)` to make a rule judge the tests instead; a test is
a definition that Blood marks as a test, or one in a test file (`*_tests.blood`, `*_test.blood`, `*_spec.blood`,
`tests.blood`, or below `tests/`). `matches_manifests` checks both shipped code and tests with or without `tests_of`.

## Known problems

`record_of(problems)` returns a plain text record, one problem per line, sorted, with the `text` only.
`without_recorded(problems, record)` drops problems whose text is in the record; a recorded problem that no longer exists
is reported too, so the record can only shrink. Texts do not change with line numbers, with the middle of a way, or with
the uses that make a circle, but they do change when a definition that the text names is renamed. Writing the record is
a step a person takes on purpose; nothing writes it during a test run. A small `main` writes it:

```blood
pub fn main() needs { std.sys.Fs, std.sys.Process } fails { std.sys.IoError, bloodarch.Unreadable } {
    let project = bloodarch.read_project(bloodarch.Source {})?
    let problems = bloodarch.has_no_circles(project)
    std.sys.write_text("known.txt", bloodarch.record_of(problems))?
}
```

The test reads it with `let left = bloodarch.without_recorded(problems, std.sys.Fs.read_text("known.txt")?)`.

## Limits

Tried with Blood 0.0.30.

- Operations of a service cannot be named, only the service: a rule names `std.sys.Fs`, not
  `std.sys.Fs.read_text`.
- A `main` that provides `std.sys.Host` and only calls helpers appears as a user of `std.sys.Host`, not of
  `std.sys.Net`. Blood's own `caps` in `package.blood` covers that.
- Ways through Blood's std are not followed.
- `blood` must be on the `PATH`. `read_project` runs it twice: `blood --json map --names` lists every definition with its
  kind and file, and `blood --json show --callers --kind all NAMES` says who uses each definition, with file and line.
  The output of `blood` is not a promised format: an answer that looks different is an error with a reason, never a
  project without uses. `read_project` also refuses, with a reason, a folder `std` in the root of the project, a
  dependency whose name is not a plain text, and a project with a single definition.
- When Blood cannot tell which method a call means, it lists every candidate, so a use may be reported that is not one.
