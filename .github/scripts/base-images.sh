#!/usr/bin/env bash
# Resolves the external base images (FROM) of a Dockerfile to their current digest (of the multi-arch index).
#   base-images.sh list <Dockerfile>   prints "<ref>@sha256:<digest>" per base image, sorted
#   base-images.sh pin <Dockerfile>    same, and rewrites the FROM lines to these pinned references, so the
#                                      build uses exactly the images that are recorded in the image label
set -euo pipefail

mode=${1:?mode (list|pin) missing}
dockerfile=${2:?Dockerfile missing}

# Image references of all FROM lines, without flags (--platform=...) and without references to earlier stages
refs=$(awk '
	toupper($1) == "FROM" {
		i = 2; while ($i ~ /^--/) i++
		if (!(tolower($i) in stages)) print $i
		if (toupper($(i + 1)) == "AS") stages[tolower($(i + 2))] = 1
	}' "$dockerfile" | sort -u)
[ -n "$refs" ] || { echo "No base images found in $dockerfile" >&2; exit 1; }

pinned=()
for ref in $refs; do
	case $ref in
		*'$'*) echo "Cannot resolve base image containing variables: $ref" >&2; exit 1 ;;
		*@sha256:*) pinned+=("$ref") ;;
		*)
			# The digest of an image is the sha256 of its raw manifest
			digest=$(skopeo inspect --raw "docker://$ref" | sha256sum | cut -d' ' -f1)
			pinned+=("$ref@sha256:$digest")
			;;
	esac
done

if [ "$mode" = pin ]; then
	tmp=$(mktemp)
	awk '
		NR == FNR { ref = $0; sub(/@sha256:.*/, "", ref); pin[ref] = $0; next }
		toupper($1) == "FROM" { i = 2; while ($i ~ /^--/) i++; if ($i in pin) $i = pin[$i] }
		{ print }
	' <(printf '%s\n' "${pinned[@]}") "$dockerfile" > "$tmp"
	mv "$tmp" "$dockerfile"
elif [ "$mode" != list ]; then
	echo "Unknown mode: $mode" >&2
	exit 1
fi

printf '%s\n' "${pinned[@]}" | sort
