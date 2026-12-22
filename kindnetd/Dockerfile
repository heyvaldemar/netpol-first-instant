# kindnetd, the network plugin kind ships, rebuilt from the same source tree
# as the release kind v0.33.0 ships, with the node resource interface (NRI)
# switched on and kube-network-policies swapped for one named commit. Nothing
# but /bin/kindnetd differs from the image kind ships: the same base, the same
# command, the same flags.
#
#   docker build --build-arg VARIANT=base  --build-arg KNP_FETCH=<sha> --build-arg KNP_REV=<sha> kindnetd
#   docker build --build-arg VARIANT=pr458 --build-arg KNP_FETCH=refs/pull/458/head --build-arg KNP_REV=<sha> kindnetd
#
# base465 and pr465 are the same pair for pull request 465, which supersedes 458.
#
# VARIANT <name>-strict is the same build with the controller's
# StrictMode on, as kube-network-policies' own binary runs it.
#
# KNP_FETCH is what to fetch from kubernetes-sigs/kube-network-policies, KNP_REV
# the commit it must turn out to be: a pull request that moves fails the build
# instead of being measured under the old name.
ARG GO_IMAGE=docker.io/library/golang:1.27.4-alpine@sha256:0a5f7fe796599ff487605987432e7619ae45beeb2fba4c2ce0b907879932aebf
ARG KINDNETD_IMAGE=docker.io/kindest/kindnetd:v20260820-69b56db7@sha256:526969f0a1a7a788a7a96f53a4ad3b51607bde7bb2841edf52a02916e8d52650

FROM ${GO_IMAGE} AS build
RUN apk add --no-cache git python3
# kind v0.33.0 (tag commit): images/kindnetd there is what kindnetd v20260820-69b56db7 was built from.
ARG KIND_REV=407a9675e6d9af1200b5f57f9ca52ec6cdacce74
ARG KNP_FETCH
ARG KNP_REV
ARG VARIANT
WORKDIR /kind
RUN git init -q . \
 && git remote add origin https://github.com/kubernetes-sigs/kind \
 && git fetch -q --depth 1 origin "$KIND_REV" \
 && git checkout -q FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "$KIND_REV"
WORKDIR /knp
RUN git init -q . \
 && git remote add origin https://github.com/kubernetes-sigs/kube-network-policies \
 && git fetch -q --depth 1 origin "$KNP_FETCH" \
 && git checkout -q FETCH_HEAD \
 && test "$(git rev-parse HEAD)" = "$KNP_REV"
COPY wire_nri.py /wire_nri.py
WORKDIR /kind/images/kindnetd
RUN python3 /wire_nri.py "$VARIANT" cmd/kindnetd/main.go && git -C /kind diff -U1
ENV CGO_ENABLED=0 GOFLAGS=-mod=mod GOTOOLCHAIN=local
RUN go mod edit -replace=sigs.k8s.io/kube-network-policies=/knp \
 && go mod tidy \
 && go build -trimpath -o /kindnetd ./cmd/kindnetd \
 && sha256sum /kindnetd \
 && go version -m /kindnetd | grep -E 'kube-network-policies|containerd/nri'

FROM ${KINDNETD_IMAGE}
ARG KIND_REV=407a9675e6d9af1200b5f57f9ca52ec6cdacce74
ARG KNP_REV
ARG VARIANT
COPY --from=build /kindnetd /bin/kindnetd
LABEL netpol.kindnetd.variant="$VARIANT" netpol.kindnetd.kind-rev="$KIND_REV" netpol.kindnetd.knp-rev="$KNP_REV"
