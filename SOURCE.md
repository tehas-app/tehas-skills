# Where skills/ came from

Kind: reference

The folders under `skills/` are copied byte for byte from tehas-industry,
and are never edited here (AGENTS.md). A change comes by a new copy of a
released tag, and this file is written again in the same commit.
`scripts/check_source.py`, in the `docs` job, fails when the tree and the
table below differ in a file, a byte, a name or an executable bit. The
mode column is `x` for a file the source has executable (git's 100755)
and `-` for the others (100644).

| What | Value |
| --- | --- |
| repository | `tehas-app/tehas-industry` |
| tag | `v2.2.0-beta.4` |
| commit | `4c3e3a523edc58bce4581e4124224dbb87dfa513` |
| copied | the ten folders `skills/millwright*` |
| local changes | none |

The release package of industry v2.2.0-beta.4 ships nine of the ten
folders: it leaves out `millwright-release`. Its other files are the same
as these, byte for byte, and its `skills/COMMIT` names the commit above.

Paths in the skills that name tehas-industry's own tree (such as
`crates/millwright/tests/it/factory.rs`) stay as written: they point at
the core. `skills/millwright/scripts/test.sh` builds `industry-millwright`
with cargo in tehas-industry's tree when `INDUSTRY_MILLWRIGHT` is not set,
which cannot work here. So it is run through `scripts/test-skills.sh`,
which always sets it, and test.sh stays unchanged.

## Files

| Path | mode | sha256 |
| --- | --- | --- |
| `skills/millwright-audit/SKILL.md` | `-` | `56ff144e368faf51dce975890821fae0e149a1c45da75eb7efb4ff543c0a5e7e` |
| `skills/millwright-brainstorm/SKILL.md` | `-` | `e7b1ddc286cc22841a5ae724b316f7b7e409d24a27fba973139121ac77fa4a12` |
| `skills/millwright-diagnose/SKILL.md` | `-` | `2a0eb82356492b942fd11302a2ca551021deb0f80cb4877361a81157c34d20f7` |
| `skills/millwright-disk/SKILL.md` | `-` | `f3ac3f42ef08eebc5edc3cc1d98ccb4a5a325bd5724c5d85e88ea387eb8fe292` |
| `skills/millwright-disk/cruft/README.md` | `-` | `36306ea4a1cc611a04f467aeb524a6ee347006bebb569263438f223ea4ecc6f8` |
| `skills/millwright-disk/cruft/adapter-tehas.md` | `-` | `56b69013a2f433c34ff43f81113921366336fb0acde2b0d2f3fb1c40f5c9a115` |
| `skills/millwright-disk/cruft/lang-rust.md` | `-` | `4f01f7337268dd8cb3cc8c27d6697019d4f623b46ba043e02280e83eceb3310b` |
| `skills/millwright-improve/SKILL.md` | `-` | `aad710e68d35574be28caa296398348159abbbb43eb776aae84d8b7527c9b79b` |
| `skills/millwright-release/SKILL.md` | `-` | `fb3e4fa95da7ebd0f7477d1342cc2fad346f13db1d4f00ab1da4baabe5728434` |
| `skills/millwright-remanufacture/SKILL.md` | `-` | `926e7c01aefa79c26700ebd64aad9385308688132725d54db8d9bd9ad33872d4` |
| `skills/millwright-shape/SKILL.md` | `-` | `8acc82ac54ddffe30942fec12da7105d702d400f45ab1f75cec3d246b533257c` |
| `skills/millwright-triage/SKILL.md` | `-` | `907aebdc1c2457431a22daa736c7803d37f3c25be28faf5b46cac12498c32e2c` |
| `skills/millwright/SKILL.md` | `-` | `c7bec031e2ab433c414e3bb3c38affd69eef718ca4fb821a143f4f5fcac0f2cd` |
| `skills/millwright/adapters/tehas/README.md` | `-` | `a615b129f3d03a80c722b184d862ba94f14f9a1f3f9998c3967f022aa8c36049` |
| `skills/millwright/adapters/tehas/audits.md` | `-` | `0661efd69fcc11c942ffe378f4c73f7addcc499b534dc9f72351809407192b9b` |
| `skills/millwright/adapters/tehas/causes.md` | `-` | `dfa586e1ac8f894cf79fee64ea0090526b7f00199503f67ae21f7de3edc54418` |
| `skills/millwright/adapters/tehas/factory.sh` | `x` | `90d61e7b8bb84cfa62df7101c135134372c1e0a8712a251af8a48d3c5a87344c` |
| `skills/millwright/adapters/tehas/parks.md` | `-` | `e9f3ab3d85e74f04ec248942988942b67bf05977d3c6c90ffc3a59be16ebbe4e` |
| `skills/millwright/adapters/tehas/planning.md` | `-` | `88238c168a591d638fc1b15bb533bb4a1e292ce247ed29c43e0bd87facb78425` |
| `skills/millwright/adapters/tehas/releases.md` | `-` | `db02d781f517a9dfa425851b672f3029fc4081152960b8d1707bc6740f2e9316` |
| `skills/millwright/adapters/tehas/triage.md` | `-` | `77e78e1bab3a6d9456eeb799d75af8e3bc74a2c3661837c28d46f569b1b271ca` |
| `skills/millwright/adapters/tehas/writing-issues.md` | `-` | `3af5ef8f288e10d28ae1e9dec3aa54a31f16a94f91bc44402bae0b2afe911cbd` |
| `skills/millwright/references/approvals.md` | `-` | `bfc59e9b9a47f0c4eac3c1b69fb19b1edaf40716855c0f39dc3fe8246949b02f` |
| `skills/millwright/references/down.md` | `-` | `334dd93d2e402d5f1537d5672e367c003712e3ca7d97f2d936701a2310ccd583` |
| `skills/millwright/references/epics.md` | `-` | `422e3d4c57534f6c264504d10f76bc3323b8d4583f3ffac0f82da271e957d89d` |
| `skills/millwright/references/feed.md` | `-` | `f6a16162b89e854d5a0685d41dee22decbf5f8565c636ae3892338cc5a5452a1` |
| `skills/millwright/references/holds.md` | `-` | `d98768bd32197a6199e8ffb370f4f233a21d9e4b6fd757c23aef00275af1f086` |
| `skills/millwright/references/learning.md` | `-` | `f2c08cffa98abaf56a90bf6f9211e8d7d7a53214476def9fdffc8ed76ee65ee4` |
| `skills/millwright/references/messages.md` | `-` | `3c5a24160a29f0a8572b7de232431cc7c6c7ba4d901eb3fc7dc55448de33772d` |
| `skills/millwright/references/monitoring.md` | `-` | `d032ffd8611e6ac5c1ca7d421708ec8313d5a210a3b4485c6e8029373af019bf` |
| `skills/millwright/references/report.md` | `-` | `edce3cc6b2a8ab0d21e9dacbb667f1628ea44bdf376bad719fa61be661571f55` |
| `skills/millwright/references/setup.md` | `-` | `ad7f601bd9aeea96979ed2c860503f20f42ac0d8a847bf9d6d3f1bdfd43f2d1d` |
| `skills/millwright/references/stuck-factory.md` | `-` | `ab068f5b04e3165f96ef6b5803c9baba7c8912491b0cf995447aef8e72b56955` |
| `skills/millwright/references/stuck-pull-requests.md` | `-` | `62ba387e95766c2dc1321970209b9300d0316cf56b14f9d4f47fd31b887b87fa` |
| `skills/millwright/references/tools.md` | `-` | `a0877dbc38eda663ff704a3533d8fe88394d3a0cd8f24494810f45e639a6ec5d` |
| `skills/millwright/references/unstick.md` | `-` | `6eb2798b783d5a3e6b807a561ecf7ed72a5fee1d9dc397c7a72844f4ab2504e5` |
| `skills/millwright/scripts/approvals` | `x` | `d742505220c702be57192b6039cdcb461d3291fd87072973663fdd8d62caf4fc` |
| `skills/millwright/scripts/audit-agent` | `x` | `c3d8016c3615c8167ecf42d8a35f7b491de99dc02097a5337fedea5c27908c88` |
| `skills/millwright/scripts/factory` | `x` | `2db93c0e3696d0a9fc14940a2b8ddf29c18380f353182e4b7a960604b1719903` |
| `skills/millwright/scripts/file-issue` | `x` | `c650a5c6226c4a563c11a4f683440a9c31e9da340dc5d198be5c35f76b12e275` |
| `skills/millwright/scripts/industry` | `x` | `c21543ff9705a9ef32da0a11fc78e8ab63d4260b06a14cdce8f4ea02af728a9e` |
| `skills/millwright/scripts/mw-env.sh` | `-` | `a2f5259389a415663b2ae8ad59dcc142594a06b79fb87b55ab753bbbd32abc16` |
| `skills/millwright/scripts/mw-mem` | `x` | `fa8216862b37e0ca7adaf068603869ef6f67c4cb81be21babcc67c02e0591960` |
| `skills/millwright/scripts/pseudonym` | `x` | `b28ba440db3f385b83b7ec865ef18e9355ee192f000c7c82e579e6efa82353cc` |
| `skills/millwright/scripts/queue` | `x` | `e814e7e53b46c8a86359f075a8dd95fc1aae7b5d2f12a81c224d4c285a5ca6f2` |
| `skills/millwright/scripts/release` | `x` | `e68599b930eaf35e8a04ace6f6e893772762319262401fbe725c01e509bebbdd` |
| `skills/millwright/scripts/reserved` | `x` | `440bbfe6be02a8e19bd229482b2d242636e42c48d73cebcf471e0f56a5663be8` |
| `skills/millwright/scripts/test.sh` | `x` | `9f4ef97aeb8809d3b2a21598a52e3d13d2340f85fc52398602c7212918cf1ec3` |
| `skills/millwright/traits/README.md` | `-` | `957393a44628c157b38e292155548a6f506fcd06544602dba7d8660ae55be6f0` |
| `skills/millwright/traits/lang-bash.md` | `-` | `e79c4838e71d921cbae0819f391e46bf0ea34e296696bd68f0f7512c74e60578` |
| `skills/millwright/traits/lang-rust.md` | `-` | `5e99742e561551dcae85dd9b8640e5ff9450dd947770dc852b669664b982a7ac` |
