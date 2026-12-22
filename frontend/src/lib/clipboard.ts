export type ClipboardPayload =
  | { kind: "image"; file: File; previewUrl: string }
  | { kind: "text"; text: string };

/**
 * Extract clipboard payload from a browser paste event, ALWAYS prioritizing screenshot images first.
 */
export function extractClipboardPayload(e: ClipboardEvent): ClipboardPayload | null {
  const dt = e.clipboardData;
  if (!dt) return null;

  // Priority 1: Screenshot / copied image
  for (const item of Array.from(dt.items)) {
    if (item.kind === "file" && item.type.startsWith("image/")) {
      const blob = item.getAsFile();
      if (blob) {
        const ext = blob.type.split("/")[1]?.replace("jpeg", "jpg") || "png";
        const file = new File([blob], `whatsapp_screenshot_${Date.now()}.${ext}`, {
          type: blob.type || "image/png",
        });
        return { kind: "image", file, previewUrl: URL.createObjectURL(file) };
      }
    }
  }

  for (const f of Array.from(dt.files)) {
    if (f.type.startsWith("image/")) {
      return { kind: "image", file: f, previewUrl: URL.createObjectURL(f) };
    }
  }

  // Priority 2: Copied WhatsApp text / URL
  const txt = dt.getData("text/plain")?.trim();
  if (txt) {
    return { kind: "text", text: txt };
  }
  return null;
}

/**
 * Read screenshot image (priority) or text directly from the system clipboard on button click.
 */
export async function readSystemClipboard(): Promise<ClipboardPayload | null> {
  if (!navigator.clipboard) {
    throw new Error("Clipboard API unavailable in this browser context. Use Ctrl+V directly.");
  }

  // Priority 1: Async rich clipboard items (captures Windows Snipping Tool / PrintScreen PNGs!)
  if (typeof navigator.clipboard.read === "function") {
    try {
      const items = await navigator.clipboard.read();
      for (const item of items) {
        const imgType = item.types.find((t) => t.startsWith("image/"));
        if (imgType) {
          const blob = await item.getType(imgType);
          const ext = imgType.split("/")[1]?.replace("jpeg", "jpg") || "png";
          const file = new File([blob], `whatsapp_screenshot_${Date.now()}.${ext}`, {
            type: imgType,
          });
          return { kind: "image", file, previewUrl: URL.createObjectURL(file) };
        }
      }
      for (const item of items) {
        if (item.types.includes("text/plain")) {
          const blob = await item.getType("text/plain");
          const txt = (await blob.text()).trim();
          if (txt) return { kind: "text", text: txt };
        }
      }
    } catch (err) {
      // Fall through to readText if rich clipboard permission isn't granted
      if (typeof navigator.clipboard.readText !== "function") {
        throw err;
      }
    }
  }

  if (typeof navigator.clipboard.readText === "function") {
    const txt = (await navigator.clipboard.readText()).trim();
    if (txt) return { kind: "text", text: txt };
  }

  return null;
}
