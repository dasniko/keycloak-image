#!/usr/bin/env python3
"""Renders a static HTML page listing every build (X.Y.Z-N) of a public GHCR image with its digest.

Usage: tag-overview.py <image, e.g. ghcr.io/dasniko/keycloak> <output file>

All data is read from the registry (anonymous pull token), so the page always reflects what is really published.
"""
import datetime
import html
import json
import os
import re
import sys
import urllib.request

ACCEPT = ", ".join([
	"application/vnd.oci.image.index.v1+json",
	"application/vnd.docker.distribution.manifest.list.v2+json",
	"application/vnd.oci.image.manifest.v1+json",
	"application/vnd.docker.distribution.manifest.v2+json",
])
BUILD_TAG = re.compile(r"^(\d+)\.(\d+)\.(\d+)-(\d+)$")
BASE_IMAGES_LABEL = os.environ.get("BASE_IMAGES_LABEL", "de.n-k.keycloak.base-images")


class Registry:
	def __init__(self, image):
		self.host, self.repo = image.split("/", 1)
		url = f"https://{self.host}/token?scope=repository:{self.repo}:pull"
		with urllib.request.urlopen(url) as r:
			self.token = json.load(r)["token"]

	def get(self, path, accept=ACCEPT, method="GET"):
		headers = {"Authorization": f"Bearer {self.token}", "Accept": accept}
		req = urllib.request.Request(f"https://{self.host}/v2/{self.repo}/{path}", headers=headers, method=method)
		return urllib.request.urlopen(req)

	def tags(self):
		tags, path = [], "tags/list?n=1000"
		while path:
			with self.get(path) as r:
				tags += json.load(r).get("tags") or []
				link = re.search(r'<([^>]+)>;\s*rel="next"', r.headers.get("Link", ""))
			path = link.group(1).split(f"/v2/{self.repo}/", 1)[1] if link else None
		return tags

	def digest(self, ref):
		with self.get(f"manifests/{ref}", method="HEAD") as r:
			return r.headers["Docker-Content-Digest"]

	def manifest(self, ref):
		with self.get(f"manifests/{ref}") as r:
			return r.headers["Docker-Content-Digest"], json.load(r)

	def config(self, digest):
		with self.get(f"blobs/{digest}", accept="*/*") as r:
			return json.load(r)


def build_info(registry, tag):
	digest, manifest = registry.manifest(tag)
	if "manifests" in manifest:
		platforms = [f"{m['platform']['os']}/{m['platform']['architecture']}" for m in manifest["manifests"]]
		# Labels and creation date are the same for all platforms, so the first image is enough
		_, manifest = registry.manifest(manifest["manifests"][0]["digest"])
	else:
		platforms = []
	config = registry.config(manifest["config"]["digest"])
	if not platforms:
		platforms = [f"{config.get('os')}/{config.get('architecture')}"]
	labels = (config.get("config") or {}).get("Labels") or {}
	return {
		"tag": tag,
		"version": tuple(int(n) for n in BUILD_TAG.match(tag).groups()),
		"digest": digest,
		"platforms": platforms,
		"created": config.get("created", "")[:10],
		"base_images": labels.get(BASE_IMAGES_LABEL, "").split(),
		"aliases": [],
	}


def base_image_html(ref):
	name, _, digest = ref.partition("@")
	short = name.rsplit("/", 1)[-1]
	return f'<span title="{html.escape(ref)}">{html.escape(short)} <code>{html.escape(digest[7:19])}</code></span>'


def row_html(build):
	superseded = not build["aliases"]
	aliases = " ".join(f"<code>{html.escape(a)}</code>" for a in build["aliases"]) or "<em>superseded by a newer build</em>"
	digest = html.escape(build["digest"])
	return f"""
			<tr{' class="superseded"' if superseded else ''}>
				<td><code>{html.escape(build["tag"])}</code></td>
				<td>{aliases}</td>
				<td class="digest"><code>{digest}</code> <button type="button" data-copy="{digest}" title="Copy digest">copy</button></td>
				<td>{html.escape(build["created"])}</td>
				<td>{"<br>".join(html.escape(p) for p in build["platforms"])}</td>
				<td>{"<br>".join(base_image_html(b) for b in build["base_images"]) or "&ndash;"}</td>
			</tr>"""


def render(image, builds):
	lines = {}
	for build in sorted(builds, key=lambda b: b["version"], reverse=True):
		lines.setdefault(build["version"][:2], []).append(build)
	sections = "".join(f"""
	<section>
		<h2>{major}.{minor}</h2>
		<table>
			<colgroup><col style="width: 8rem"><col style="width: 12rem"><col><col style="width: 7rem"><col style="width: 7rem"><col style="width: 13rem"></colgroup>
			<thead>
				<tr><th>Build</th><th>Also tagged as</th><th>Digest</th><th>Built</th><th>Platforms</th><th>Base images</th></tr>
			</thead>
			<tbody>{"".join(row_html(b) for b in line_builds)}
			</tbody>
		</table>
	</section>""" for (major, minor), line_builds in lines.items())

	repo = ""
	if os.environ.get("GITHUB_REPOSITORY"):
		url = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ['GITHUB_REPOSITORY']}"
		repo = f' Built by <a href="{html.escape(url)}">{html.escape(url.split("://", 1)[1])}</a>.'
	generated = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
	image = html.escape(image)

	return f"""<!DOCTYPE html>
<html lang="en">
<head>
	<meta charset="utf-8">
	<meta name="viewport" content="width=device-width, initial-scale=1">
	<title>{image} &ndash; Image Tags</title>
	<style>
		:root {{ color-scheme: light dark; --muted: #6b7280; --line: #d1d5db; --head: #f3f4f6; }}
		@media (prefers-color-scheme: dark) {{ :root {{ --muted: #9ca3af; --line: #374151; --head: #1f2937; }} }}
		body {{ font-family: system-ui, sans-serif; margin: 2rem auto; max-width: 90rem; padding: 0 1rem; line-height: 1.5; }}
		h1 {{ margin-bottom: .25rem; }}
		.intro, .superseded, footer {{ color: var(--muted); }}
		table {{ border-collapse: collapse; width: 100%; font-size: .9rem; table-layout: fixed; }}
		th, td {{ border-bottom: 1px solid var(--line); padding: .4rem .6rem; text-align: left; vertical-align: top; }}
		th {{ background: var(--head); }}
		code {{ font-family: ui-monospace, monospace; }}
		.nowrap {{ white-space: nowrap; }}
		td.digest code {{ word-break: break-all; }}
		button {{ font-size: .75rem; cursor: pointer; }}
		section {{ margin-top: 2rem; }}
	</style>
</head>
<body>
	<h1><code>{image}</code></h1>
	<p class="intro">
		Unofficial Keycloak container images, including bugfix releases of maintained release lines that upstream doesn't publish images for.{repo}
	</p>
	<p>
		Every build has an immutable tag <code>X.Y.Z-N</code>. The tags <code>X.Y.Z</code>, <code>X.Y</code> and <code>latest</code> move to the newest build.
		To get exactly one image forever, pull by digest: <code class="nowrap">docker pull {image}@sha256:&hellip;</code>
	</p>
	{sections}
	<footer><p>Generated {generated}</p></footer>
	<script>
		document.querySelectorAll("button[data-copy]").forEach(button => button.addEventListener("click", () =>
			navigator.clipboard.writeText(button.dataset.copy).then(() => {{
				button.textContent = "copied";
				setTimeout(() => button.textContent = "copy", 1500);
			}})));
	</script>
</body>
</html>
"""


def main():
	if len(sys.argv) != 3:
		sys.exit(__doc__)
	image, output = sys.argv[1:]
	registry = Registry(image)
	tags = registry.tags()

	builds = {}
	for tag in filter(BUILD_TAG.match, tags):
		build = build_info(registry, tag)
		builds[build["digest"]] = build
	# Moving tags (X.Y.Z, X.Y, latest) are assigned to the build they currently point to
	for tag in tags:
		if not BUILD_TAG.match(tag):
			build = builds.get(registry.digest(tag))
			if build:
				build["aliases"].append(tag)
			else:
				print(f"Tag {tag} does not point to any build, skipped", file=sys.stderr)
	for build in builds.values():
		build["aliases"].sort(key=lambda a: (a != "latest", -a.count("."), a))

	os.makedirs(os.path.dirname(output) or ".", exist_ok=True)
	with open(output, "w", encoding="utf-8") as f:
		f.write(render(image, builds.values()))
	print(f"Wrote {output} with {len(builds)} builds")


if __name__ == "__main__":
	main()
