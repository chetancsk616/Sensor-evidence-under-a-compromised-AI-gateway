# Registration deposit: searched-adversary campaigns on actuation-freshness firmware

Contents
- registrations/  the two registration files written BEFORE the runs they cover (PREREG_SEARCH.md; PREREG_ADAPT.md with its
  addendum), plus the frozen-hash records (confirmatory_frozen.txt, adapt_frozen.txt).
- code/           the source files whose SHA-256 hashes are listed in the registrations (the compiled simulator library is
                  rebuilt from them by tests/host/run.sh and is not included).
- results/        raw JSON and logs of the confirmatory runs (confirmatory/, adapt/).
- SHA256SUMS      checksums of every file in this deposit.

What this deposit does and does not show
Depositing it timestamps these files from the day of deposit. It does NOT prove that the registration files existed before the
runs: the earlier timestamps are the authors' own (hash and time recorded in confirmatory_frozen.txt and adapt_frozen.txt).
A registration made on an external registry BEFORE a future campaign would prove that. Everything marked exploratory in the
registration files was run before they were written. Plant: a level imposed on the sensor, not a physical process.
Keys, tokens and Wi-Fi credentials are not part of this deposit (they are not used by the simulator runs' results files).

Note on versions: tank_version_of_PREREG_SEARCH.py is the file with the hash in PREREG_SEARCH.md. authority.c in code/ is the later version
(it adds the persistent monitor) and does not match the authority.c hash in PREREG_SEARCH.md (703b29b5...), which was the working copy
before that change and is not in git; that earlier file is therefore NOT reproducible from this deposit.

Verify: `sha256sum -c SHA256SUMS` from this folder; compare the code hashes with the lists in the registration files
(tank.py in PREREG_SEARCH.md is the version before the additions of PREREG_ADAPT.md).
