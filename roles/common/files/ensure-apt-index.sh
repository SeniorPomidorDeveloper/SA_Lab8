set -eu

has_nftables_candidate() {
    metadata=$(apt-cache --no-all-versions show nftables) || return
    printf '%s\n' "$metadata" | grep -q '^Version: '
}

if has_nftables_candidate 2>/dev/null; then
    exit 0
fi

apt-get --error-on=any -o Acquire::Retries=3 update
if ! has_nftables_candidate; then
    printf '%s\n' 'APT still has no candidate for nftables after refreshing. Check the Debian repositories on this node.' >&2
    exit 1
fi
