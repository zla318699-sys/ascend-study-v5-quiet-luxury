import { getDocument, GlobalWorkerOptions, RenderingCancelledException, type PDFDocumentProxy } from "pdfjs-dist";
import worker from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import { ZoomIn, ZoomOut } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { IconButton } from "@/ds/button";
import { Skeleton } from "@/ds/layout";

GlobalWorkerOptions.workerSrc = worker;

/** The page as it was printed. Drawn to a canvas by pdf.js: nothing inside the file can run. */
export default function PdfPage({ id, page, label }: { id: string; page: number; label: string }) {
  const { t } = useTranslation();
  const canvas = useRef<HTMLCanvasElement>(null);
  const [file, setFile] = useState<PDFDocumentProxy | null>(null);
  const [failed, setFailed] = useState(false);
  const [zoom, setZoom] = useState(1);
  useEffect(() => {
    const task = getDocument({ url: `/api/v1/library/${id}/file`, withCredentials: true, wasmUrl: "/pdfjs/wasm/", standardFontDataUrl: "/pdfjs/fonts/" });
    task.promise.then(setFile, () => setFailed(true));
    return () => void task.destroy();
  }, [id]);
  useEffect(() => {
    const target = canvas.current;
    if (!file || !target) return;
    let live = true;
    let cancel = () => {};
    void file.getPage(page).then((sheet) => {
      if (!live) return;
      const width = target.parentElement?.clientWidth ?? 800;
      const sharp = Math.min(2, devicePixelRatio || 1);
      const scale = (width / sheet.getViewport({ scale: 1 }).width) * zoom;
      const viewport = sheet.getViewport({ scale: scale * sharp });
      target.width = viewport.width;
      target.height = viewport.height;
      target.style.width = `${viewport.width / sharp}px`;
      const drawing = sheet.render({ canvas: target, viewport });
      cancel = () => drawing.cancel();
      drawing.promise.catch((error: unknown) => {
        if (!(error instanceof RenderingCancelledException)) setFailed(true);
      });
    }, () => setFailed(true));
    return () => {
      live = false;
      cancel();
    };
  }, [file, page, zoom]);
  if (failed) return <p role="alert" className="py-10 text-center text-bad">{t("reader.fileFailed")}</p>;
  return (
    <div>
      <div className="mb-2 flex justify-end">
        <IconButton icon={ZoomOut} label={t("reader.zoomOut")} disabled={zoom <= 0.75} onClick={() => setZoom(zoom - 0.25)} />
        <IconButton icon={ZoomIn} label={t("reader.zoomIn")} disabled={zoom >= 3} onClick={() => setZoom(zoom + 0.25)} />
      </div>
      <div tabIndex={0} aria-label={label} role="region" className="overflow-auto rounded-control border border-line bg-white">
        {file ? null : <div role="status"><span className="sr-only">{t("reader.loadingFile")}</span><Skeleton className="h-[70dvh]" /></div>}
        <canvas ref={canvas} role="img" aria-label={label} className="mx-auto block max-w-none" />
      </div>
    </div>
  );
}
