# Changelog

## [1.3.2](https://github.com/canonical/ubuntu-sso-k8s-operator/compare/v1.3.1...v1.3.2) (2026-12-18)


### Bug Fixes

* **deps:** update dependency lightkube to v1.0.2 ([7017fe0](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/7017fe08e682ceb461221841ef6738213c674f1e))
* **deps:** update dependency lightkube to v1.0.2 ([94af16b](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/94af16b948530c3e4fc16e3a4a372a5d0dcbd3f2))
* **deps:** update dependency lightkube to v1.0.3 ([fb19f85](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/fb19f854cabfe42c46ba781aef9303cc890532ad))
* **deps:** update dependency lightkube to v1.0.3 ([#264](https://github.com/canonical/ubuntu-sso-k8s-operator/issues/264)) ([8f114b1](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/8f114b1cadc8536922046ceb42818a98abf6bcd4))
* **deps:** update dependency ops to v3.10.0 ([4951d68](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/4951d681d1dc6a921975c87225bdf2b783fcb3ef))
* **deps:** update dependency ops to v3.10.0 ([dd82bcf](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/dd82bcf2cf9cc5fbbe959da78330c02801d83052))
* **deps:** update dependency ops to v3.10.1 ([76127de](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/76127de499344c8195ef2241299e5a5242fbca91))
* **deps:** update dependency ops to v3.10.1 ([1d552ca](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/1d552caad6b8e684102f0d5323b9c07dd5695c9e))
* **deps:** update dependency ops to v3.11.0 ([06eb4fa](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/06eb4faccffbbfdacfc469fef757eca4452ccd84))
* **deps:** update dependency ops to v3.8.3 ([4152b21](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/4152b214b86f3437634df1146cab6b920a211f00))
* **deps:** update dependency ops to v3.8.3 ([a20e81f](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/a20e81ff3226ea69e8fbea308c0d18030287ea5c))
* **deps:** update dependency ops to v3.9.0 ([24f5167](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/24f5167be0cc6763d4294beb0ed5f5e642155349))
* **deps:** update dependency ops to v3.9.0 ([9d692a7](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/9d692a79b7a22a5e32dffcad526a7e42d20662ae))
* update charm dependent libs ([5b08766](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/5b08766fde3c4caba6132168170ab22016dcb518))

## [1.3.1](https://github.com/canonical/ubuntu-sso-k8s-operator/compare/v1.3.0...v1.3.1) (2026-09-30)


### Bug Fixes

* fix the image pull issue in launchpad sync cronjob ([0e0b935](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/0e0b935e12f259ec96cbb86c63bda7a55236578d))

## [1.3.0](https://github.com/canonical/ubuntu-sso-k8s-operator/compare/v1.2.0...v1.3.0) (2026-09-25)


### Features

* add juju actions for lp sso db sync cronjob ([0d84a00](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/0d84a005f59a980232c5c0c2a2343a8d8a1bda9f))


### Bug Fixes

* **deps:** update dependency dpcharmlibs-interfaces to v1.2.2 ([35f9556](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/35f95563eef3994e2540307047f4929f2affbe71))
* **deps:** update dependency dpcharmlibs-interfaces to v1.2.2 ([458dba5](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/458dba5552ae03a972c92b53a1cf11c83de4cff0))

## [1.2.0](https://github.com/canonical/ubuntu-sso-k8s-operator/compare/v1.1.3...v1.2.0) (2026-09-21)


### Features

* **charm:** replace redis relation with valkey_client relation ([4923059](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/492305912f78d446d29c2be1e1623071b596c862))
* migrate cache integration from redis to valkey ([2657180](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/2657180fe3037d58d622f3640447e8b21bf40efb))


### Bug Fixes

* **deps:** update dependency dpcharmlibs-interfaces to v1.2.1 ([b7a8f15](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/b7a8f15556b06b8f8ec5836ab9432354bef59f67))
* **deps:** update dependency dpcharmlibs-interfaces to v1.2.1 ([261863b](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/261863b4cf9f2950c65fea080112c22e1e1c17e1))

## [1.1.3](https://github.com/canonical/ubuntu-sso-k8s-operator/compare/v1.1.2...v1.1.3) (2026-09-16)


### Bug Fixes

* add charm config validation ([801a2b0](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/801a2b0791d2d88f82f8ff881aa18bdfcd3aa99a))

## [1.1.2](https://github.com/canonical/ubuntu-sso-k8s-operator/compare/v1.1.1...v1.1.2) (2026-09-04)


### Bug Fixes

* add database ssl support ([49efc24](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/49efc24f52b0c1dcfa282cbcb5e0f793d5bdab9e))
* add log lvel config ([99eebc9](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/99eebc988da7b62cdd1b722fb876f2d08a329668))
* **deps:** update dependency lightkube to v1 ([2e3ee36](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/2e3ee36b949e1f609b7dea95ec23e5bd91ff83a8))
* **deps:** update dependency lightkube to v1 ([ef27de3](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/ef27de38ab41afd95fcb35f02b533b2b83ac2e04))
* **deps:** update dependency lightkube to v1.0.1 ([104bd9d](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/104bd9da7b0db5213f1a9d918e564c6db0c60061))
* **deps:** update dependency lightkube to v1.0.1 ([deaf89f](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/deaf89fb9543f1dc3b01b518cb4b6fd00eacd210))
* **deps:** update dependency ops to v3.8.1 ([e312de1](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/e312de1be05f99f61b6fb81a2735d52fc41a6c52))
* **deps:** update dependency ops to v3.8.1 ([c34e064](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/c34e0644e97e1a93c54defb13e7aca351f3cff3d))
* **deps:** update dependency ops to v3.8.2 ([83da946](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/83da94650ba53c2e534baedecd5e4cbb36cfc48e))
* **deps:** update dependency ops to v3.8.2 ([46bd67c](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/46bd67c74108549678eeadfe745114d53343ae7a))
* fix database migration reconciliation ([bdc8c56](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/bdc8c566a45cd8d776bbdfe682db93a66f78f24d))
* fix the charm base ([b27ac5a](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/b27ac5a020a40629afecd1dbb09df203c565637e))
* fix the integration test ([1e0f556](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/1e0f556b5dfcdc41e1f45767b40acf6fa9f7a5ae))
* fix the snap juju running integration test issue ([6069d3f](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/6069d3f48fbda95e911cb7691f828ff1344fb00e))
* refactor the CharmConfig class to dynamically identify the charm config ([d84e787](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/d84e7870fd7b24a3c3e2ab8253f331699de2f26e))
* replace traefik charm with ingress-configurator charm in integration test ([c9cec5b](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/c9cec5b5acfa3c90311ac82458098999afb25890))

## [1.1.1](https://github.com/canonical/ubuntu-sso-k8s-operator/compare/v1.1.0...v1.1.1) (2026-07-06)


### Bug Fixes

* fix the workflow permissions for charm publish ([b1e0f2f](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/b1e0f2f2ebfdde15f3e35126363ce6e150a54eab))

## [1.1.0](https://github.com/canonical/ubuntu-sso-k8s-operator/compare/v1.0.2...v1.1.0) (2026-07-01)


### Features

* swap traefik-route relations for public and internal ingress ([1f8ca8e](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/1f8ca8e42da58332180de050bb5029ea129f5145))
* **terraform:** add examples/tutorial multi-model deployment ([dbc9335](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/dbc9335b0e7e54d2cb84175541c86f9f86449263))


### Bug Fixes

* fix the charm publish workflow ([bc0c3da](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/bc0c3da2c6616b641506582b80fa2b84e64a7fa5))
* fix the linting ([848d530](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/848d530d9beb5f7f74aebdabe81e757bf0b20a4c))

## [1.0.2](https://github.com/canonical/ubuntu-sso-k8s-operator/compare/v1.0.1...v1.0.2) (2026-06-26)


### Bug Fixes

* disable charmcraftcache ([bbfb551](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/bbfb551a19b870eeb28ffab645fe73e54e34efd3))
* disable charmcraftcache ([4383843](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/43838432a6d51ab0891d209c1de06f1e9c379729))

## [1.0.1](https://github.com/canonical/ubuntu-sso-k8s-operator/compare/v1.0.0...v1.0.1) (2026-06-26)


### Bug Fixes

* fix the charm publish workflow permissions ([af0ce8d](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/af0ce8dc1b06e5b2deaf467369cafa33d0fb9358))
* fix the charm publish workflow permissions ([c3e82de](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/c3e82deb200099f64e8f1652059bbc10e3c92b11))

## 1.0.0 (2026-06-25)


### Features

* add internal route ingress ([22aa89a](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/22aa89a9188ea887856cf9465b784ae15c7b8e38))
* adding charm skeleton ([9d8d531](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/9d8d531abab37aee96b599111b000984488bea7b))
* adding charm skeleton ([b9501f5](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/b9501f55c80941277357bc60de28cbbc23905efb))
* adding workload and lifecycle handlers ([86dcd0a](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/86dcd0a5a5b65faf1a26a79830fe36f8a2863244))
* adding workload and lifecycle handlers ([a7b4472](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/a7b44728953d7c69b79b441d143bdde998e9b7ed))


### Bug Fixes

* add cache integration ([03b0890](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/03b0890dd4de5afa44a7aeb2193edc8ee523ed68))
* add charm configurations ([efda127](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/efda127cbcd1346e61ccb5436545f89582218c87))
* add database migration ([60dd85b](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/60dd85b04bbfdc2420aa6fd01551878830932731))
* add django secret key to the charm ([3574ce2](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/3574ce2fe77d924ff29e0e68075d6ff9e855c2d3))
* add get-secret-key action ([f7a125a](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/f7a125a7a6325facd02178312a889e4b0ca2928c))
* add juju actions and cron job template ([f92305d](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/f92305d8d6fb730072e73e6114e6feab7092f56f))
* add juju actions and cron job template ([63bd131](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/63bd131b4bf67171877b32b79d141df390ae5e13))
* add logging integration ([27dfca9](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/27dfca9df9d1167a002d64591840bf8d7acb32ed))
* add peer data to store the application version ([0fd71b0](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/0fd71b084e7f426af3d2111b31c30ecdb7b895c7))
* add secret-changed event handling ([5cdb75e](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/5cdb75e9d725f1984f1292040f2a0f86465658e7))
* add secret-changed event handling ([504f23b](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/504f23b627e827631a25e089ade7a95003b98756))
* add statsd and raven sentry charm configs ([9b5098f](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/9b5098f1c6ede0bc9c9afd624ffa20e740cf8953))
* add the ingress integration ([98d9b0c](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/98d9b0cc038586e1241347be249f3d63d7422b17))
* add the k8s resource patching ([0c78fec](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/0c78fec884c94e7973a5b5176699394ed48ba383))
* add traefik-route integration ([4672a36](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/4672a36c7f948ff0a0d79fcf269ddb6f4fcac517))
* adjust the configuration names ([bce9338](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/bce933856dc9a15feaecdb0bf5174fafeea477b9))
* clean and make the charm running ([37325aa](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/37325aa5bee9234bc5b15a95f1e664a24b4969ac))
* clean and make the charm running ([9e26c39](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/9e26c39927a47eaca5328bcd0f8c601446515faa))
* enable pulling internal image ([c146ad1](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/c146ad13e3f2679beecc3d79797964ab2e071e1c))
* fix the application config template ([3af5442](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/3af5442c761aeef959f24eca9de688d5aa79422c))
* fix the application config template ([fdf053e](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/fdf053e5225bc48aadd9892681c05a49c5a4d453))
* fix the frontend calling backend APIs ([52c701d](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/52c701d84202480cd559ef34252cbc4f02790233))
* fix the frontend calling backend APIs ([fdce2c0](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/fdce2c0f4c13a67ed9d1284571c24acab52a88e3))
* make public-route and internal-route integration required ([7c7ef59](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/7c7ef59950d6109f9b7e7957fba50e7ab3ee0b74))
* provide env var for statsd ([7c541a1](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/7c541a1e4715922cb8180eb11af1f5c5078756ab))
* remove ingress integration ([04931e7](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/04931e747508e60bfe472fd836d24391d06ce065))
* remove unnecessary k8s statefulset ([13d9f12](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/13d9f1249fefb141a8528bd1f886090c66777413))
* resolve juju secrets in the charm configurations ([cf8b5e1](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/cf8b5e1dec1a795ec928f916e7f69d0095d949dd))
* stop using files to output application logs ([9d43819](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/9d438190def6ce4de4a45fb2375945e4b3cffc7a))
* support DB multiple replicas ([73bb6f5](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/73bb6f5d1c774d61ddf1b87fa2908b265c5fb4e9))
* support DB multiple replicas ([ae9b9da](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/ae9b9da5de840b2323c6feecd485c0b5d5558b95))
* update charm dependent libs ([da5b1ee](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/da5b1ee46afbe4de5b2073f593b610c79d055fa5))
* update terraform module ([a0cc730](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/a0cc7304c1e9cc2ccea18b8759b0d67748f43b9c))
* use dataclass for the config file class ([9abb815](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/9abb81599c2abf384764f89537fa68d045aa980a))
* write google saml credentials in container fs ([ebbe5da](https://github.com/canonical/ubuntu-sso-k8s-operator/commit/ebbe5da24493107281173f0f12fe64f061e9d604))
