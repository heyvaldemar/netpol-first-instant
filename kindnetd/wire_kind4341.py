#!/usr/bin/env python3
"""Turn on kube-network-policies' pod start fix in kind's own kindnetd.

    wire_kind4341.py cmd/kindnetd/main.go

kind's pull request 4341 moved kindnetd to kube-network-policies v1.2.0. That
release fixes issue 452 for its own binary; a project that embeds the library
opts in (pull request 465, "Special notes for your reviewer"). This applies
that opt-in to the main.go kind has at the merge of 4341, and nothing else:

    - the NRI resolver is the local resolver, where kind passes nil;
    - the pod informer the evaluator reads is wrapped with
      podinfo.NewLocalPodInformer;
    - the resolver's SetOnChange calls the controller's SyncPodIPSets.

Every anchor must be found exactly once, or this stops: a main.go that is not
the one this was written against is never half-patched.
"""
import sys

path = sys.argv[1]
src = open(path).read()


def swap(old, new):
    global src
    if src.count(old) != 1:
        raise SystemExit("anchor not found exactly once: %r" % old.splitlines()[0])
    src = src.replace(old, new)


swap('\t"sigs.k8s.io/kube-network-policies/pkg/podinfo"\n',
     '\t"sigs.k8s.io/kube-network-policies/pkg/podinfo"\n'
     '\t"sigs.k8s.io/kube-network-policies/pkg/podinfo/nri"\n')

swap('''	informerResolver, err := podinfo.NewInformerResolver(podInformer.Informer())
''', '''	var localResolver podinfo.LocalResolver
	nriSets, err := nri.NewNRIResolver(ctx, nodeName, netpolInformers.Core().V1().Namespaces())
	if err != nil {
		klog.Infof("failed to create NRI plugin, using apiserver information only: %v", err)
		nriSets = nil
	} else {
		localResolver = nriSets
	}
	localPodInformer, err := podinfo.NewLocalPodInformer(podInformer, localResolver)
	if err != nil {
		klog.Fatalf("Failed to create local pod informer: %v", err)
	}
	informerResolver, err := podinfo.NewInformerResolver(podInformer.Informer())
''')

swap('''		nodeInformer,
		nil,
''', '''		nodeInformer,
		localResolver,
''')

swap('''			podInformer,
			netpolInformer,
''', '''			localPodInformer,
			netpolInformer,
''')

swap('''		} else {
			go func() {
				select {
				case <-hasNetPol:
''', '''		} else {
			if nriSets != nil {
				// A no-op until the controller's first sync, which reads the same sandboxes.
				nriSets.SetOnChange(func(syncCtx context.Context) {
					if err := networkPolicyController.SyncPodIPSets(syncCtx); err != nil {
						klog.ErrorS(err, "syncing nftables pod IP sets failed")
					}
				})
			}
			go func() {
				select {
				case <-hasNetPol:
''')

open(path, "w").write(src)
