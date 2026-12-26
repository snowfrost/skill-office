import { existsSync, readdirSync, readFileSync } from "fs";
import { join, basename } from "path";
import { PDFDocument } from "pdf-lib";

interface PageInfo {
  filename: string;
  path: string;
  index: number;
  promptPath?: string;
}

function parseArgs(): { dir: string; output?: string } {
  const args = process.argv.slice(2);
  let dir = "";
  let output: string | undefined;

  for (let i = 0; i < args.length; i++) {
    if (args[i] === "--output" || args[i] === "-o") {
      output = args[++i];
    } else if (!args[i].startsWith("-")) {
      dir = args[i];
    }
  }

  if (!dir) {
    console.error("Usage: bun merge-to-pdf.ts <comic-dir> [--output filename.pdf]");
    process.exit(1);
  }

  return { dir, output };
}

function findComicPages(dir: string): PageInfo[] {
  const pattern = /^(\d+)-(cover|page)(?:-[^/\\]+)?\.(png|jpe?g)$/i;
  const backup = /-backup-\d{8}-\d{6}(?:-\d+)?\./i;
  const files = new Set(readdirSync(dir, { withFileTypes: true }).filter(e => e.isFile()).map(e => e.name));
  // The approved storyboard.md is authoritative. Only legacy folders without it use discovery.
  const names = files.has("storyboard.md")
    ? readFileSync(join(dir, "storyboard.md"), "utf8").split(/\r?\n/)
        .map(line => line.trim().match(/^(?:\*\*)?(?:Filename|文件名)(?:\*\*)?[:：](?:\*\*)?\s*(.*)$/i))
        .filter((m): m is RegExpMatchArray => !!m)
        .map(m => m[1].replace(/^`|`$/g, ""))
    : [...files].filter(file => pattern.test(file) && !backup.test(file))
        .sort((a, b) => parseInt(a, 10) - parseInt(b, 10));
  if (!names.length) throw new Error("No active images found. Check storyboard.md and its Filename entries.");
  let expected = /^0+-cover/i.test(names[0]) ? 0 : 1;
  return names.map(filename => {
    const match = filename.match(pattern);
    if (!match || backup.test(filename) || !files.has(filename)) {
      throw new Error("Missing or invalid storyboard.md image: " + filename);
    }
    const index = Number(match[1]);
    if (index !== expected++ || (index === 0) !== (match[2].toLowerCase() === "cover")) {
      throw new Error("Missing, duplicate or out-of-order image: " + filename);
    }
    const prompt = join(dir, "prompts", filename.replace(/\.[^.]+$/, ".md"));
    return { filename, path: join(dir, filename), index, promptPath: existsSync(prompt) ? prompt : undefined };
  });
}

async function createPdf(pages: PageInfo[], outputPath: string) {
  const pdfDoc = await PDFDocument.create();
  pdfDoc.setAuthor("baoyu-comic");
  pdfDoc.setSubject("Generated Comic");

  for (const page of pages) {
    const imageData = readFileSync(page.path);
    const ext = page.filename.toLowerCase();
    const image = ext.endsWith(".png")
      ? await pdfDoc.embedPng(imageData)
      : await pdfDoc.embedJpg(imageData);

    const { width, height } = image;
    const pdfPage = pdfDoc.addPage([width, height]);

    pdfPage.drawImage(image, {
      x: 0,
      y: 0,
      width,
      height,
    });

    console.log(`Added: ${page.filename}${page.promptPath ? " (prompt available)" : ""}`);
  }

  const pdfBytes = await pdfDoc.save();
  await Bun.write(outputPath, pdfBytes);

  console.log(`\nCreated: ${outputPath}`);
  console.log(`Total pages: ${pages.length}`);
}

async function main() {
  const { dir, output } = parseArgs();
  const pages = findComicPages(dir);

  const dirName = basename(dir) === "comic" ? basename(join(dir, "..")) : basename(dir);
  const outputPath = output || join(dir, `${dirName}.pdf`);

  console.log(`Found ${pages.length} pages in: ${dir}\n`);

  await createPdf(pages, outputPath);
}

main().catch((err) => {
  console.error("Error:", err.message);
  process.exit(1);
});
