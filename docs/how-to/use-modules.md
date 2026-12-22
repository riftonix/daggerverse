# Use Modules From This Repository

Reusable Dagger modules live under `modules/`. Ready-to-run CI jobs belong under `scenarios/`.

Use this command shape from the repository root:

```bash
dagger api call -m ./modules/<module> <function> [arguments]
```

For example:

```bash
dagger api call -m ./modules/git get-tags --source=.
```

## Pass Source Directories

Most modules and scenarios accept the primary input directory as `source`. The
source path is resolved from the directory where you run the `dagger` command,
not from the module directory.

Use `source` for the main tree being operated on: a repository checkout, chart,
site, image build tree, or IaC project. Keep secondary inputs descriptive. For
example, Helm CI keeps `charts_path`, `base_ref`, `head_ref`, and `values`;
Docker and container image calls keep `context_path`, `dockerfile_path`, and
`bake_path`.

`source` only identifies the directory tree passed to Dagger. CI provider
workflows stay responsible for event rules, checkout depth and refs, preview URL
calculation, publication timing, deployment cleanup, and pull request or merge
request comments. Compute those provider-specific values in GitHub Actions,
GitLab CI, or another workflow layer, then pass explicit inputs to modules and
scenarios.

For a chart inside this repository:

```bash
dagger api call -m ./modules/helm lint --source=./modules/helm/tests/charts/ns-configurator
```

For an external chart:

```bash
dagger api call -m ./modules/helm lint --source=../my-project/charts/my-chart
```

For a static site scenario call, pass the site directory as constructor
`source` before the operation name. Pin the Hugo runtime image tag in CI when
site rendering must be reproducible:

```bash
dagger api call -m ./scenarios/static-site \
  --source=./site \
  --hugo-image-tag=0.165.0-10.7.1 \
  verify-site \
  --site-base-url=https://example.com/ \
  --site-engine=hugo
```

The Hugo site must commit `package.json` and `package-lock.json`. Configure
Docsy as `@docsy/theme` with `themesDir: node_modules`; no `go.mod` is needed.

Image-backed modules use `image_registry`, `image_repository`, and `image_tag`
to select their image. Where supported, `container_user_id` optionally overrides
the execution UID. Scenarios prefix inputs with the tool name, such as
`hugo_image_tag` and `hugo_container_user_id`. See
[Runtime image input conventions](../reference/runtime-images.md).

## Use Local Module Dependencies

Scenarios can depend on local modules. For example, a Helm CI scenario can depend on the local `helm` and `git` modules:

```json
{
  "name": "helm",
  "source": "../../modules/helm"
}
```

This keeps local development self-contained while keeping reusable modules separate from concrete CI jobs.
