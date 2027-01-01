# TEST key material — never trust, never deploy

Every key and certificate in this directory (and in
`tests/config-corpus/certbot-vhost/live/`) is TEST material generated
for the TLS rig with the host openssl (Ed25519 CA "lobo TEST CA",
leaf CN=localhost SAN DNS:localhost; an RSA pair kept ONLY to prove
the named-unsupported refusal; `reordered.pem` is the fullchain with
the blocks deliberately swapped for the leaf-first error's test;
`other.key` is a second Ed25519 key for the pair-mismatch error's
test). The private keys are PUBLIC by construction — they are in a
git tree. Nothing here is trusted by anything outside this
repository's test harness: the interop harness injects the CA only
into its own openssl invocations (env/flag), never a system store.

`dhparam.pem` (lobo#38) is RFC 7919's ffdhe2048 group as
`openssl genpkey -genparam -algorithm DH -pkeyopt dh_param:ffdhe2048`
writes it (OpenSSL 3.6.4 on a Linux host): public parameters, no key. It is
the file `tests/config/ssl_dhparam.lu` loads to show a real
`ssl_dhparam` passes `-t`.

`ca2.crt` is a second Ed25519 CA, "lobo TEST CA 2", with a leaf for
localhost it signed (`ca2-leaf.crt`, `ca2-leaf.key`), and
`leaf-with-public.key` is `leaf.key` again in the longer PKCS#8 form that
carries the public key (RFC 8410). The base64 of `ca2.crt`, of
`leaf-with-public.key` and of the first certificate in `alt-fullchain.pem`
ends in a single `=`, which `tests/proxy/pem_lengths_e2e.lu` needs.
