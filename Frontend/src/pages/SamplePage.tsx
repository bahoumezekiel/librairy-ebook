/**
 * Lecteur d'extrait : les premières pages d'un livre payant, sans compte ni paiement.
 *
 * Même barre et même rendu que le lecteur d'un livre acheté, à dessein : le visiteur
 * essaie l'outil en même temps que le livre. Ce qui change tient en deux endroits — la
 * fin du parcours et la barre du bas, qui l'une et l'autre proposent le livre complet.
 */

import { ArrowLeft, BookX, LoaderCircle } from "lucide-react";
import { motion } from "motion/react";
import { useCallback, useState } from "react";
import { Link, useParams } from "react-router";

import type { CatalogBook } from "@/api/types";
import { useBook, useSampleFile } from "@/features/public/data";
import { BAR_BUTTON, ZoomControl } from "@/features/reader/chrome";
import { PdfViewer } from "@/features/reader/PdfViewer";
import { formatMoney } from "@/lib/format";

const LABEL = "text-xs font-bold uppercase tracking-[0.18em]";
const BUY =
  "inline-flex items-center justify-center bg-brand px-6 text-sm font-bold text-ink transition-colors duration-150 hover:bg-brand-hover";

/** Le prix du livre, ou `null` s'il est gratuit — un gratuit n'a pas d'extrait à vendre. */
const priceOf = (book: CatalogBook | undefined) =>
  book && !book.is_free && book.price !== null ? formatMoney(book.price) : null;

/** Panneau de fin, affiché sous la dernière page de l'extrait. */
function End({ book }: { book: CatalogBook }) {
  return (
    <div className="w-full max-w-[820px] border border-white/10 bg-white/[0.04] p-8 text-center text-white sm:p-10">
      <p className={`text-brand ${LABEL}`}>Fin de l'extrait</p>
      <h2 className="mt-4 text-2xl font-bold">La suite est dans le livre complet</h2>
      <p className="mt-2 text-sm text-white/60">
        {book.title} — {book.author}
      </p>
      <Link to={`/livres/${book.slug}`} className={`mt-8 h-12 ${BUY}`}>
        Acheter — {priceOf(book)}
      </Link>
    </div>
  );
}

function Message({ title, text, slug }: { title: string; text: string; slug: string }) {
  return (
    <div className="grid h-full place-items-center px-6 text-center text-white">
      <div className="max-w-md">
        <span className="mx-auto grid size-16 place-items-center bg-brand text-ink">
          <BookX className="size-8" aria-hidden />
        </span>
        <h1 className="mt-6 text-2xl font-bold">{title}</h1>
        <p className="mt-3 text-white/70">{text}</p>
        <Link
          to={`/livres/${slug}`}
          className="mt-8 grid h-12 place-items-center border border-white/25 px-6 text-sm font-bold text-white transition-colors duration-150 hover:bg-white/10"
        >
          Revenir à la fiche du livre
        </Link>
      </div>
    </div>
  );
}

export function SamplePage() {
  const { slug = "" } = useParams();
  const book = useBook(slug);
  const sample = useSampleFile(book.data?.sample);
  const [zoom, setZoom] = useState(1);
  const [progress, setProgress] = useState("");
  const [failed, setFailed] = useState(false);

  const onProgress = useCallback((page: number, pages: number) => setProgress(`Page ${page} / ${pages}`), []);
  const onError = useCallback(() => setFailed(true), []);

  const data = book.data;
  const price = priceOf(data);
  const missing = book.isError || (data !== undefined && !data.sample);
  const broken = failed || sample.isError;

  return (
    <div
      className="fixed inset-0 flex select-none flex-col bg-[#1b2230] print:hidden"
      onContextMenu={(event) => event.preventDefault()}
    >
      <header className="flex h-16 shrink-0 items-center gap-3 border-b border-white/10 bg-ink px-3 text-white sm:px-5">
        <Link
          to={`/livres/${slug}`}
          className={BAR_BUTTON}
          aria-label="Revenir à la fiche du livre"
          title="Revenir à la fiche du livre"
        >
          <ArrowLeft className="size-5" aria-hidden />
        </Link>
        <div className="min-w-0 flex-1">
          <p className="truncate text-sm font-bold">{data?.title ?? "Extrait"}</p>
          <p className="truncate text-xs text-white/60">{data?.author}</p>
        </div>
        {/* Masqué sur téléphone : il y écraserait le titre, et la barre du bas le dit déjà. */}
        <span className={`hidden shrink-0 bg-brand px-3 py-1.5 text-ink sm:block ${LABEL}`}>Extrait</span>
        {progress && <p className="hidden shrink-0 text-sm tabular-nums text-white/75 md:block">{progress}</p>}
        <ZoomControl zoom={zoom} onChange={setZoom} />
      </header>

      <main className="relative min-h-0 flex-1">
        {missing ? (
          <Message
            slug={slug}
            title="Pas d'extrait pour ce livre"
            text="Ce livre n'en propose pas — il est peut-être gratuit, et se télécharge alors en entier."
          />
        ) : broken ? (
          <Message
            slug={slug}
            title="Extrait illisible"
            text="L'extrait n'a pas pu être ouvert. La fiche du livre, elle, reste accessible."
          />
        ) : !data || !sample.data ? (
          <div className="grid h-full place-items-center text-white" role="status">
            <div className="text-center">
              <LoaderCircle className="mx-auto size-10 animate-spin text-brand" aria-hidden />
              <p className="mt-4 text-sm text-white/70">Ouverture de l'extrait…</p>
            </div>
          </div>
        ) : (
          <motion.div className="h-full" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.4 }}>
            <PdfViewer
              data={sample.data}
              zoom={zoom}
              onProgress={onProgress}
              onError={onError}
              footer={<End book={data} />}
            />
          </motion.div>
        )}
      </main>

      {price && (
        <footer className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-t border-white/10 bg-ink px-4 py-3 sm:px-5">
          <p className="text-xs text-white/60">Extrait gratuit · la suite est dans le livre complet</p>
          <Link to={`/livres/${slug}`} className={`h-11 ${BUY}`}>
            Acheter — {price}
          </Link>
        </footer>
      )}
    </div>
  );
}
