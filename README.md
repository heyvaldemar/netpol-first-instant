# netpol-first-instant

A measurement, not a tool: does a pod's NetworkPolicy hold from the pod's very
first instant? Each run is a fresh [kind](https://kind.sigs.k8s.io/) cluster
with one network plugin (kindnet, with the pods on runc or on gVisor, Calico or
Cilium), a namespace whose policy allows no egress but one canary, and pods
whose entrypoint sends from the first millisecond to a server on the runner and
to `1.1.1.1:80`.

- `probe/` the probe: one static Go binary in an empty image.
- `run.sh` one run; `summarize.py` counts what answered.
- `tests/recorded/` one recorded run per network plugin, which `tests/check_recorded.py` counts again on every push (the Verify workflow).
- `.github/workflows/measure.yml` runs the matrix on demand:

```bash
gh workflow run measure.yml
```

Results are the workflow runs' artifacts and summaries.

`kindnetd/` rebuilds kindnetd, the plugin kind ships, from the source of kind
v0.33.0 with [kube-network-policies](https://github.com/kubernetes-sigs/kube-network-policies)'
node resource interface (NRI) resolver switched on, at one named commit, so a
change to kube-network-policies can be measured next to the image kind ships:

```bash
gh workflow run measure.yml -f runs='[1]' -f arms='[
  {"cni": "kindnet"},
  {"cni": "kindnet", "kindnetd": "base"},
  {"cni": "kindnet", "kindnetd": "pr458"}]'
```

`base` is the commit [kubernetes-sigs/kube-network-policies#458](https://github.com/kubernetes-sigs/kube-network-policies/pull/458)
branched from, `pr458` its head; the build fails if the pull request has moved
from the commit the run was told to expect. `base465` and `pr465` are the same
pair for [#465](https://github.com/kubernetes-sigs/kube-network-policies/pull/465),
which supersedes it; both also mount the node's `/var/run/netns` into kindnetd.
Any of them with `-strict` (list them in the `builds` input) has the controller's
StrictMode on, which kindnetd leaves off and kube-network-policies' own binary
turns on. A run whose kindnetd never reached the container runtime, or whose
strict-mode kindnetd never enforced on existing connections, is not counted.
