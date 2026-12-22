#!/usr/bin/env python3
"""Wire kube-network-policies' NRI pod IP resolver into kindnetd's main.go.

    wire_nri.py base|pr458|base465|pr465 cmd/kindnetd/main.go

kind v0.33.0's kindnetd builds kube-network-policies' controller from the
apiserver's view of the pods only. The variants hand it the NRI resolver
the way kube-network-policies' own binary does at the commit they are built
against:

    base   the commit the pull request branched from: the NRI resolver is the
           local resolver, NewNRIResolver(ctx, node, namespaces).
    pr458  the pull request's head: NewNRIResolver also gets the apiserver
           resolver, and the resolver is also an evaluator, which is what
           adds a new pod's IP to the dataplane before its containers start.
    base465
           the commit pull request 465 branched from, wired like base.
    pr465  pull request 465's head: the pod informer the evaluator reads is
           wrapped with podinfo.NewLocalPodInformer, and the resolver's
           SetOnChange calls the controller's SyncPodIPSets, in the order
           cmd/kube-network-policies/standard/main.go does it.

    base-strict, pr458-strict, base465-strict, pr465-strict
           the same, with the controller's StrictMode on, as
           kube-network-policies' own binary runs by default: changes to the
           network policies also reach established connections. kindnetd
           leaves it off.

Every anchor must be found exactly once, or this stops: a main.go that is not
the one this was written against is never half-patched.
"""
import sys

variant, path = sys.argv[1], sys.argv[2]
name, _, suffix = variant.partition("-")
if name not in ("base", "pr458", "base465", "pr465") or variant not in (name, name + "-strict"):
    raise SystemExit("variant must be base, pr458, base465 or pr465, with or without -strict")
pr = name == "pr458"
overlay = name == "pr465"
strict = suffix == "strict"

src = open(path).read()


def swap(old, new):
    global src
    if src.count(old) != 1:
        raise SystemExit("anchor not found exactly once: %r" % old.splitlines()[0])
    src = src.replace(old, new)


swap('\t"sigs.k8s.io/kube-network-policies/pkg/podinfo"\n',
     '\t"sigs.k8s.io/kube-network-policies/pkg/podinfo"\n'
     '\t"sigs.k8s.io/kube-network-policies/pkg/podinfo/nri"\n')

swap('''		podInfoProvider := podinfo.NewInformerProvider(
			podInformer,
			informersFactory.Core().V1().Namespaces(),
			nodeInformer,
			[]podinfo.IPResolver{informerResolver},
		)
''', '''		// The node resource interface tells kube-network-policies about a pod's IPs
		// from the container runtime, before the pod's containers start.
		var localResolver podinfo.LocalResolver
''' + ('''		var nriEvaluator api.PolicyEvaluator
''' if pr else '') + ('''		var nriSets *nri.NRIResolver
''' if overlay else '') + '''		nriIPResolver, err := nri.NewNRIResolver(ctx, nodeName, informersFactory.Core().V1().Namespaces()''' + (', informerResolver' if pr else '') + ''')
		if err != nil {
			klog.Infof("failed to create NRI plugin, using apiserver information only: %v", err)
		} else {
			localResolver = nriIPResolver
''' + ('''			nriEvaluator = nriIPResolver
''' if pr else '') + ('''			nriSets = nriIPResolver
''' if overlay else '') + '''		}
''' + ('''		localPodInformer, err := podinfo.NewLocalPodInformer(podInformer, localResolver)
		if err != nil {
			klog.Fatalf("Failed to create local pod informer: %v", err)
		}
''' if overlay else '') + '''		podInfoProvider, err := podinfo.NewInformerProvider(
			podInformer,
			informersFactory.Core().V1().Namespaces(),
			nodeInformer,
			localResolver,
			[]podinfo.IPResolver{informerResolver},
		)
		if err != nil {
			klog.Fatalf("Failed to create pod info provider: %v", err)
		}
''')

if pr:
    swap('''		policyEngine := networkpolicy.NewPolicyEngine(
			podInfoProvider,
			[]api.PolicyEvaluator{stdNetPolEvaluator},
		)
''', '''		evaluators := []api.PolicyEvaluator{stdNetPolEvaluator}
		if nriEvaluator != nil {
			// It never decides about a packet; it tells the dataplane which IPs to process.
			evaluators = append(evaluators, nriEvaluator)
		}
		policyEngine := networkpolicy.NewPolicyEngine(podInfoProvider, evaluators)
''')

if overlay:
    swap('''			podInformer,
			informersFactory.Networking().V1().NetworkPolicies(),
''', '''			localPodInformer,
			informersFactory.Networking().V1().NetworkPolicies(),
''')
    swap('''			go func() {
				_ = networkPolicyController.Run(ctx)
			}()
''', '''			go func() {
				_ = networkPolicyController.Run(ctx)
			}()
			if nriSets != nil {
				syncSets := func(syncCtx context.Context) {
					if err := networkPolicyController.SyncPodIPSets(syncCtx); err != nil {
						klog.ErrorS(err, "syncing nftables pod IP sets failed")
					}
				}
				nriSets.SetOnChange(syncSets)
				// Catch any sandbox change that raced between initial sync and SetOnChange.
				syncSets(ctx)
			}
''')

if strict:
    swap('\t\tNFTableName:         "kindnet-network-policies",\n',
         '\t\tNFTableName:         "kindnet-network-policies",\n'
         '\t\tStrictMode:          true,\n')

open(path, "w").write(src)
