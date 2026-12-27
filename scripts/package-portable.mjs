#!/usr/bin/env node
// Cross-platform portable packager for AutoExplorer via AutoPacs.

import { chmodSync, cpSync, existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { parseArgs } from "node:util";

const repoRoot = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const defaultOs = process.platform === "win32" ? "windows" : "linux";
const defaultArch = process.arch === "arm64" ? "aarch64" : process.arch === "x64" ? "x86_64" : process.arch;

async function main() {
  const { values } = parseArgs({
    options: {
      "output-dir": { type: "string" },
      commit: { type: "string" },
      tag: { type: "string" },
      version: { type: "string" },
      os: { type: "string" },
      arch: { type: "string" },
      exe: { type: "string" },
      packager: { type: "string" },
      "pacs-root": { type: "string" },
      products: { type: "string" },
      approvals: { type: "string" },
      "patch-from-dir": { type: "string" },
      "release-notes": { type: "string" },
    },
  });

  const outputDir = values["output-dir"];
  const commit = values.commit;
  const tag = values.tag;
  const osName = values.os || defaultOs;
  const arch = values.arch || defaultArch;
  const pacsRoot = resolve(values["pacs-root"] || join(repoRoot, "..", "auto-pacs"));

  if (!outputDir) throw new Error("--output-dir is required");
  if (!commit || !/^[0-9a-f]{40}$/u.test(commit)) throw new Error("--commit must be 40 lowercase hex chars");
  if (!tag) throw new Error("--tag is required");

  const { packagePayload, verifyPayload } = await import(pathToFileURL(join(pacsRoot, "scripts", "package-payload.mjs")).href);

  const ext = osName === "windows" ? ".exe" : "";
  const entryName = `auto-explorer${ext}`;
  const exePath = resolve(values.exe || join(repoRoot, "dist", "portable", entryName));
  if (!existsSync(exePath)) {
    throw new Error(`missing portable executable: ${exePath} (run tools/portable/build_portable.py first)`);
  }

  const stage = mkdtempSync(join(tmpdir(), "auto-explorer-pkg-"));
  try {
    const inputDir = join(stage, "input");
    mkdirSync(inputDir, { recursive: true });

    const pacRaw = readFileSync(join(repoRoot, "pac.at"), "utf8");
    const verMatch = /version:\s*"([^"]+)"/u.exec(pacRaw);
    const effectiveVersion = values.version || verMatch?.[1] || "0.1.1";
    const effectivePac = join(stage, "pac.at");
    writeFileSync(
      effectivePac,
      pacRaw.replace(/version:\s*"[^"]+"/u, `version: "${effectiveVersion}"`),
      "utf8",
    );

    const stagedExe = join(inputDir, entryName);
    cpSync(exePath, stagedExe);
    if (osName !== "windows") {
      try {
        chmodSync(stagedExe, 0o755);
      } catch {}
    }

    const packager = values.packager || process.env.PACS_PACKAGER;
    const products = values.products || join(pacsRoot, "catalog", "products.at");
    const approvals = values.approvals || join(pacsRoot, "catalog", "approved-repositories.json");

    const res = packagePayload({
      inputDir,
      pac: effectivePac,
      outputDir,
      emitFilemap: true,
      patchFromDir: values["patch-from-dir"],
      os: osName,
      arch,
      commit,
      tag,
      entrypoint: entryName,
      releaseNotes: values["release-notes"],
      products,
      approvals,
      packager,
    });

    const absOut = resolve(outputDir);
    const verified = verifyPayload({
      pac: effectivePac,
      outputDir: absOut,
      os: osName,
      arch,
      commit,
      tag,
      entrypoint: entryName,
      releaseNotes: values["release-notes"],
      products,
      approvals,
      packager,
    });
    if (!verified.verified) {
      throw new Error("packagePayload verify-only failed");
    }

    const artifactRaw = readFileSync(join(absOut, "artifact.json"), "utf8");
    const uniqueArtifactName = `${res.zip}.artifact.json`;
    writeFileSync(join(absOut, uniqueArtifactName), artifactRaw, "utf8");

    process.stdout.write(
      `${JSON.stringify({ ...res, artifact_asset: uniqueArtifactName, sha256: verified.sha256, bytes: verified.bytes, verified: verified.verified }, null, 2)}\n`,
    );
  } finally {
    rmSync(stage, { recursive: true, force: true });
  }
}

main().catch((err) => {
  process.stderr.write(`package-portable failed: ${err.message}\n`);
  process.exitCode = 1;
});
