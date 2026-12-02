#!/bin/sh
# workspace-local jcode launcher: config, sessions and logs stay in tools/jcode-home,
# and the tokenharbor key comes from tools/jcode-home/tokenharbor.key (chmod 600),
# falling back to the harness credential store. The key is never copied into config.
d=$(CDPATH= cd -- "$(dirname -- "$(readlink -f -- "$0")")" && pwd)
JCODE_HOME="$d/../jcode-home"
export JCODE_HOME
if [ -z "${TOKEN_HARBOR_API_KEY:-}" ]; then
    if [ -r "$JCODE_HOME/tokenharbor.key" ]; then
        TOKEN_HARBOR_API_KEY=$(cat "$JCODE_HOME/tokenharbor.key")
        export TOKEN_HARBOR_API_KEY
    elif [ -r /root/.dsh/.credentials.yaml ]; then
        eval "$(python3 -c "import re,shlex;t=open('/root/.dsh/.credentials.yaml').read();m=re.search(r'^\s+TOKEN_HARBOR_API_KEY:\s*(\S+)\s*$',t,re.M);print('export TOKEN_HARBOR_API_KEY='+shlex.quote(m.group(1))) if m else None")"
    fi
fi
# endpoint, key variable and default model used by the tokenharbor profile
JCODE_OPENAI_COMPAT_API_BASE="${JCODE_OPENAI_COMPAT_API_BASE:-https://tokenharbor.ai/v1}"
JCODE_OPENAI_COMPAT_API_KEY_NAME="${JCODE_OPENAI_COMPAT_API_KEY_NAME:-OPENAI_COMPAT_API_KEY}"
JCODE_OPENAI_COMPAT_DEFAULT_MODEL="${JCODE_OPENAI_COMPAT_DEFAULT_MODEL:-deepseek-v4.1-flash-1017}"
export JCODE_OPENAI_COMPAT_API_BASE JCODE_OPENAI_COMPAT_API_KEY_NAME JCODE_OPENAI_COMPAT_DEFAULT_MODEL
# openai-compatible auth probes and smoke tests read the generic key variable
if [ -n "${TOKEN_HARBOR_API_KEY:-}" ]; then
    OPENAI_COMPAT_API_KEY="${OPENAI_COMPAT_API_KEY:-$TOKEN_HARBOR_API_KEY}"
    export OPENAI_COMPAT_API_KEY
fi
# select the tokenharbor profile ([providers.tokenharbor] in config.toml) for every call,
# so `jcode`, `jcode repl`, `jcode run` and `jcode model list` show tokenharbor and its models;
# an explicit provider flag on the command line wins, and JCODE_DEFAULT_PROVIDER_PROFILE=""
# turns the selection off
profile="${JCODE_DEFAULT_PROVIDER_PROFILE-tokenharbor}"
if [ -n "$profile" ]; then
    for a in "$@"; do
        case "$a" in
            --provider-profile|--provider-profile=*|-p|--provider|--provider=*) profile="" ;;
        esac
    done
fi
if [ -n "$profile" ]; then
    set -- --provider-profile "$profile" "$@"
fi
JCODE_NO_TELEMETRY=1 DO_NOT_TRACK=1 exec "$d/jcode-launch" "$@"
