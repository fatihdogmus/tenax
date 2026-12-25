# BloodArch

Rules about the structure of a [Blood](https://github.com/anomalyco/blood) project, checked by an ordinary test, like
[ArchUnit](https://www.archunit.org) for Java.

Blood does not check the `deps` of the packages in a workspace: a package can use another one that its `package.blood` does
not list, and two packages can use each other. BloodArch finds this.

## Use

Add the package to `test_deps`, and write a test:

```blood
test "every package uses only what it may" {
    provide { std.sys.Host } {
        let project = bloodarch.read_project(.{})?
        let problems = bloodarch.uses_only_allowed(project, [
            bloodarch.Allowed { package: "shop-web", uses: ["shop-stock"] },
            bloodarch.Allowed { package: "shop-stock", uses: [] },
        ])
        problems.append_move(bloodarch.has_no_circles(project))
        std.test.assert_msg(problems.is_empty(), std.text.join(problems, "\n"))
    }
}
```

A failure names both sides:

```
shop-stock/fake uses shop-web/forms, but shop-stock may not use shop-web
these packages use each other in a circle: shop-stock, shop-web
```

## Rules

Each rule returns its problems as sentences. An empty list means that the rule holds.

| Rule | What it reports |
|---|---|
| `uses_only_allowed(project, allowed)` | A use between two packages that the list does not allow, and a package that the list forgets |
| `has_no_circles(project)` | Packages that use each other, directly or through others. Folders of one package may |
| `declares_ffi_only_in(project, names)` | A package that declares `ffi` in its `package.blood`, but is not named |
| `never_uses(project, from, to)` | A use from one of the places in `from`, or a folder below it, to one in `to` |

A rule that names a package or place that does not exist reports that too. Otherwise a typing mistake or a renamed folder
would switch the rule off, and nobody would notice.

## Places

A place is a folder with code, written as the name of its package and the path below it: `shop-stock` or `shop-stock/fake`. So
a rule stays right when the whole package moves. Packages from elsewhere have the name that `package.lock` gives them.
`uses_only_allowed` judges who uses them, but not what they use themselves.

## Limits

- The uses come from `blood map --deps`, so the smallest unit is a folder, not a file.
- Test files (`*_tests.blood`) are left out: a test may use what the shipped code may not.
- `blood map` does not count a method call when it cannot tell which method is meant.
- `blood` must be on the `PATH`. `read_project` runs it twice.
- Tried with Blood 0.0.23.
