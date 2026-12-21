# Sourced by the two CI guests. KVM devices can be re-created between boots.
accelerator() {
    acceleration=(-accel tcg)
    if [[ -c /dev/kvm ]]; then
        if [[ ${GITHUB_ACTIONS:-} == true && ! -w /dev/kvm ]]; then
            sudo setfacl -m "u:$USER:rw" /dev/kvm || :
        fi
        if [[ -w /dev/kvm ]]; then acceleration=(-accel kvm -accel tcg); fi
    fi
}
