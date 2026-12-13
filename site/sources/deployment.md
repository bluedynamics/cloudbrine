---
description: Cloudbrine Deployment brings Plone onto Kubernetes with generated manifests, a cache operator and configuration from environment variables.
---

# Cloudbrine Deployment

Cloudbrine Deployment is a set of tools for running Plone in containers and on Kubernetes.
The family serves the third of the {ref}`three ideas <ideas>`: at home on Kubernetes.
It has no main package, and each of its three packages has a role of its own:

- Cloudbrine Deployment CDK8s (`cdk8s-plone`) generates the Kubernetes manifests for Plone.
- cloud-vinyl runs Vinyl Cache clusters as a Kubernetes operator.
- Cloudbrine Deployment Config (`plone.registryfromenviron`) overrides Plone registry values from environment variables.

[plone.observability](https://plone.github.io/plone.observability/) and [cookiecutter-zope-instance](https://plone.github.io/cookiecutter-zope-instance/) are maintained in the Plone organisation and work with the stack.

## Packages

```{cloudbrine-packages} deployment
```

## How the parts work together

You describe a Plone site in TypeScript or Python with the constructs of Cloudbrine Deployment CDK8s.
`cdk8s synth` turns this code into plain Kubernetes manifests.
You apply them with `kubectl` or through a GitOps controller.

- The construct `Plone` creates the Deployments and Services for the Plone backend and, with Volto, for the frontend.
- The construct `PloneVinylCache` adds a `VinylCache` resource for a cache in front of Plone.
- cloud-vinyl picks up this resource in the cluster and runs the Vinyl Cache pods.
  It generates the cache configuration (VCL) and pushes it to each ready pod.
- Plone can send its purge requests to the invalidation service of cloud-vinyl, which passes each request on to all cache pods.
- Cloudbrine Deployment Config reads registry values, such as the address for purge requests, from environment variables.
  The same Plone image can then run with different settings in development, staging and production.

cookiecutter-zope-instance writes a Zope configuration that can use Cloudbrine Database (`zodb-pgjsonb`).
plone.observability gives Kubernetes separate liveness, readiness and startup probes for Plone.

The documentation of [Cloudbrine Deployment CDK8s](https://bluedynamics.github.io/cdk8s-plone/), [cloud-vinyl](https://bluedynamics.github.io/cloud-vinyl/) and [Cloudbrine Deployment Config](https://github.com/bluedynamics/plone-registryfromenviron#readme) has the steps and the options.
