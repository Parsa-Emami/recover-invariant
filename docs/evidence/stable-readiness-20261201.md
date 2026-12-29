# Stable release evidence — 2026-12-01

## Reproducible PostgreSQL candidate

The two patched builds on 2026-11-30 had different local image IDs. An [initial repeat build](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46578251113/job/142406058317) confirmed the difference was confined to the last image layer. CI stopped before executing the image. The next revision disabled the timestamped APK transaction log in the runtime layer, retained the APK package database, and recorded the signed package transaction in CI output.

At [candidate e94e5b1](https://github.com/Parsa-Emami/recover-invariant/commit/e94e5b1ab664e175f4b84c60eeb8a3074c13ec2f), [the hosted job](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46578534035/job/142406996182) built twice with separate contexts and without cache. It hashed the OCI manifest, config and all layers in both layouts and obtained the same manifest digest:

    sha256:2e5700456880090576af542df7becb791595ebf4e2f64811bf85359b8855cfcd

The matching local image ID was `1bd6da4ad0327a91d393b50e728fc57ef6aa12de0fa2cc2b2aeef8742bfdc3f5`. Trivy checked this image and reported zero High and zero Critical findings with APK and gosu coverage. All four synthetic cases passed on rootless Podman 4.9.3, including SIGTERM and cleanup. A [second hosted attempt](https://github.com/Parsa-Emami/recover-invariant/actions/runs/46578534035/job/142407625879) rebuilt the same manifest and image ID twice, then passed the same scan and four cases. The positive cases measured 1,847 ms and 1,359 ms, respectively, with a 60 s synthetic gap in both attempts. These results apply to the tested Linux amd64 toolchain and image, with full release artifact provenance, SBOM and product acceptance still open.

## External acceptance

- [Issue #35](https://github.com/Parsa-Emami/recover-invariant/issues/35) requests three opt-in recovery-workflow interviews. The verified interview count is zero.
- [Issue #31](https://github.com/Parsa-Emami/recover-invariant/issues/31) identifies the exact candidate and reproduction protocol. The verified independent tester count is zero.
- The candidate PR remains a draft. The [release blocker register](../../release-readiness.json) remains active, and the tag and distribution workflow stays disabled pending the recorded release requirements.
