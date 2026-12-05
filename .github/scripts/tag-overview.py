#!/usr/bin/env python3
"""Renders a static HTML site listing every build (X.Y.Z-N) of a public GHCR image with its digest.

Usage: tag-overview.py <image, e.g. ghcr.io/dasniko/keycloak> <output directory>

All build data is read from the registry (anonymous pull token), so the page always reflects what is really published.
Per Keycloak version it links the upstream changes: the commits since the previous patch version (upstream has no release notes
for backports) and the upgrade notes from the tag's sources, if there are any (checked anonymously on raw.githubusercontent.com).
The layout is the Miniport theme by HTML5 UP (CC BY 3.0), its static files are copied from pages/ in this repository.
"""
import datetime
import html
import json
import os
import re
import shutil
import sys
import urllib.error
import urllib.request

ACCEPT = ", ".join([
	"application/vnd.oci.image.index.v1+json",
	"application/vnd.docker.distribution.manifest.list.v2+json",
	"application/vnd.oci.image.manifest.v1+json",
	"application/vnd.docker.distribution.manifest.v2+json",
])
BUILD_TAG = re.compile(r"^(\d+)\.(\d+)\.(\d+)-(\d+)$")
BASE_IMAGES_LABEL = os.environ.get("BASE_IMAGES_LABEL", "de.n-k.keycloak.base-images")
PAGES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "pages")
FONT_AWESOME = "https://cdnjs.cloudflare.com/ajax/libs/font-awesome/5.15.4/css/all.min.css"
TITLE = "Community Container Images for Keycloak"
DESCRIPTION = ("Automatically built Keycloak container images for all bugfix releases of maintained release lines, "
	"with all builds, tags and digests at a glance.")
# JPEG on purpose: WebP isn't reliably shown in link previews (e.g. LinkedIn, older WhatsApp clients)
SOCIAL_IMAGE = "https://www.n-k.de/images/keycloak-community-container-images.jpg"
UPSTREAM = "https://github.com/keycloak/keycloak"
UPGRADE_NOTES = "docs/documentation/upgrading/topics/changes/changes-{}_{}_{}.adoc"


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


def has_upgrade_notes(version):
	"""Upstream only adds an upgrade notes file for patch versions with notable changes."""
	tag = ".".join(map(str, version))
	req = urllib.request.Request(f"https://raw.githubusercontent.com/keycloak/keycloak/{tag}/{UPGRADE_NOTES.format(*version)}",
		method="HEAD")
	try:
		with urllib.request.urlopen(req):
			return True
	except urllib.error.HTTPError as error:
		if error.code == 404:
			return False
		raise


def e(value):
	return html.escape(str(value))


def base_image_html(ref):
	name, _, digest = ref.partition("@")
	return f'<span title="{e(ref)}">{e(name.rsplit("/", 1)[-1])} <code>{e(digest[7:19])}</code></span>'


def changes_html(build):
	major, minor, patch = build["version"][:3]
	version = f"{major}.{minor}.{patch}"
	# Upstream patch numbers have no gaps, so the predecessor is always Z-1; X.Y.0 has official release notes instead
	if patch == 0:
		links = [f'<a href="{UPSTREAM}/releases/tag/{version}">Release notes</a>']
	else:
		previous = f"{major}.{minor}.{patch - 1}"
		links = [f'<a href="{UPSTREAM}/compare/{previous}...{version}" title="Commits since {previous}">Commits</a>']
	if build["upgrade_notes"]:
		links.append(f'<a href="{UPSTREAM}/blob/{version}/{UPGRADE_NOTES.format(major, minor, patch)}">Upgrade notes</a>')
	return "<br>".join(links)


def row_html(image, build):
	aliases = "".join(f'<span class="tag{" latest" if a == "latest" else ""}">{e(a)}</span>' for a in build["aliases"])
	reference = f"{image}@{build['digest']}"
	return f"""
								<tr{' class="superseded" title="Superseded by a newer build"' if not build["aliases"] else ""}>
									<td><code>{e(build["tag"])}</code></td>
									<td>{aliases or "&ndash;"}</td>
									<td>{changes_html(build)}</td>
									<td>
										<code title="{e(build["digest"])}">{e(build["digest"][:19])}&hellip;</code>
										<button type="button" class="copy icon solid fa-copy" data-copy="{e(reference)}"
											title="Copy {e(reference)}"><span class="label">Copy</span></button>
									</td>
									<td>{e(build["created"])}</td>
									<td>{", ".join(e(p.split("/", 1)[-1]) for p in build["platforms"])}</td>
									<td>{"<br>".join(base_image_html(b) for b in build["base_images"]) or "&ndash;"}</td>
								</tr>"""


def line_html(image, line, builds, style):
	anchor = "v" + line.replace(".", "-")
	newest = builds[0]
	return f"""
		<!-- {e(line)} -->
			<article id="{anchor}" class="wrapper {style}">
				<div class="container">
					<header>
						<h2>Keycloak <strong>{e(line)}</strong></h2>
						<p>Newest build: <code>{e(newest["tag"])}</code>, built {e(newest["created"])}</p>
					</header>
					<div class="box builds">
						<table class="default">
							<thead>
								<tr><th>Build</th><th>Tags</th><th>Changes</th><th>Digest</th><th>Built</th><th>Platforms</th><th>Base images</th></tr>
							</thead>
							<tbody>{"".join(row_html(image, b) for b in builds)}
							</tbody>
						</table>
					</div>
				</div>
			</article>
"""


def render(image, builds):
	lines = {}
	for build in sorted(builds, key=lambda b: b["version"], reverse=True):
		lines.setdefault(f"{build['version'][0]}.{build['version'][1]}", []).append(build)

	repo_url = None
	if os.environ.get("GITHUB_REPOSITORY"):
		repo_url = f"{os.environ.get('GITHUB_SERVER_URL', 'https://github.com')}/{os.environ['GITHUB_REPOSITORY']}"
	repo_button = f"""
							<a href="{e(repo_url)}" class="button large icon brands fa-github">&nbsp; Source on GitHub</a>""" if repo_url else ""
	nav = "".join(f'<li><a href="#v{line.replace(".", "-")}">{e(line)}</a></li>' for line in lines)
	first = next(iter(lines), None)
	browse_button = f"""
							<a href="#v{first.replace(".", "-")}" class="button large">Browse builds</a>""" if first else ""
	sections = "".join(line_html(image, line, line_builds, ("style2", "style3")[i % 2])
		for i, (line, line_builds) in enumerate(lines.items()))
	generated = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
	image = e(image)
	# GitHub Pages URL of the repository, for og:url (left out when rendered outside of GitHub Actions)
	page_url = ""
	if os.environ.get("GITHUB_REPOSITORY"):
		owner, name = os.environ["GITHUB_REPOSITORY"].split("/", 1)
		page_url = f"""
		<link rel="canonical" href="https://{e(owner.lower())}.github.io/{e(name)}/" />
		<meta property="og:url" content="https://{e(owner.lower())}.github.io/{e(name)}/" />"""

	return f"""<!DOCTYPE HTML>
<!--
	Layout: Miniport by HTML5 UP
	html5up.net | @ajlkn
	Free for personal and commercial use under the CCA 3.0 license (html5up.net/license)
-->
<html lang="en">
	<head>
		<meta charset="utf-8" />
		<title>{TITLE}</title>
		<meta name="viewport" content="width=device-width, initial-scale=1" />
		<meta name="description" content="{e(DESCRIPTION)}" />{page_url}
		<meta property="og:type" content="website" />
		<meta property="og:title" content="{TITLE}" />
		<meta property="og:description" content="{e(DESCRIPTION)}" />
		<meta property="og:image" content="{SOCIAL_IMAGE}" />
		<meta property="og:image:type" content="image/jpeg" />
		<meta property="og:image:width" content="1200" />
		<meta property="og:image:height" content="630" />
		<meta property="og:image:alt" content="{TITLE}" />
		<meta name="twitter:card" content="summary_large_image" />
		<link rel="stylesheet" href="{FONT_AWESOME}" />
		<link rel="stylesheet" href="assets/css/main.css" />
		<link rel="stylesheet" href="assets/css/overview.css" />
	</head>
	<body>

		<!-- Nav -->
			<nav id="nav">
				<ul class="container">
					<li><a href="#top">Top</a></li>
					{nav}
					<li><a href="#tags">Tags</a></li>
				</ul>
			</nav>

		<!-- Home -->
			<article id="top" class="wrapper style1">
				<div class="container">
					<header>
						<h1><strong>Community Container Images</strong> for Keycloak</h1>
					</header>
					<p>
						Unofficial Keycloak container images, including bugfix releases of maintained release lines
						that the Keycloak project doesn't publish images for.
						Every build listed here is available from the GitHub Container Registry:
					</p>
					<code class="pull">docker pull {image}:latest</code>
					<ul class="actions">
						<li>{browse_button}</li>
						<li>{repo_button}</li>
					</ul>
				</div>
			</article>
{sections}
		<!-- Tags -->
			<article id="tags" class="wrapper style4">
				<div class="container medium">
					<header>
						<h2>Which tag should I use?</h2>
					</header>
					<dl>
						<dt><code>X.Y.Z-N</code></dt><dd>Exactly this build of this Keycloak version. Never changes.</dd>
						<dt><code>X.Y.Z</code></dt><dd>The newest build of this Keycloak version.</dd>
						<dt><code>X.Y</code></dt><dd>The newest build of the newest patch version of this release line.</dd>
						<dt><code>latest</code></dt><dd>The newest build of the newest Keycloak version overall.</dd>
					</dl>
					<p>
						When the base images get security fixes, the newest patch version of each release line is rebuilt with the next build number.
						To get exactly one image forever, pull by digest (the copy button next to each digest gives you the full reference).
					</p>
					<footer>
						<p class="maintainer">
							Maintained with <span class="icon solid fa-heart" title="love"><span class="label">love</span></span>
							by <a href="https://github.com/dasniko">dasniko</a>
						</p>
						<p class="disclaimer">
							A community project, not affiliated with or endorsed by the Keycloak project.
							Provided as is, without warranties or support of any kind. Use at your own risk.
						</p>
						<p class="disclaimer">
							Keycloak&trade; is a trademark of The Linux Foundation&reg;. Keycloak is a Cloud Native Computing Foundation incubating project.
						</p>
						<ul id="copyright">
							<li>Not an official Keycloak image</li><li>Generated {generated}</li><li>Design: <a href="https://html5up.net">HTML5 UP</a></li>
						</ul>
					</footer>
				</div>
			</article>

		<script>
			document.querySelectorAll("button[data-copy]").forEach(button => button.addEventListener("click", () =>
				navigator.clipboard.writeText(button.dataset.copy).then(() => {{
					button.classList.add("copied");
					setTimeout(() => button.classList.remove("copied"), 1500);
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
	upgrade_notes = {}
	for build in builds.values():
		build["aliases"].sort(key=lambda a: (a != "latest", -a.count("."), a))
		version = build["version"][:3]
		if version not in upgrade_notes:
			upgrade_notes[version] = has_upgrade_notes(version)
		build["upgrade_notes"] = upgrade_notes[version]

	shutil.copytree(PAGES_DIR, output, dirs_exist_ok=True)
	with open(os.path.join(output, "index.html"), "w", encoding="utf-8") as f:
		f.write(render(image, builds.values()))
	print(f"Wrote {output} with {len(builds)} builds")


if __name__ == "__main__":
	main()
