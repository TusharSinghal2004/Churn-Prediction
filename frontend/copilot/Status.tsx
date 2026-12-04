import { LoaderCircle } from "lucide-react";
import type { Feedback } from "./api";

export function Status({ feedback }: { feedback?: Feedback }) {
  return <p role="status" className={`status inline-flex items-center gap-2 ${feedback?.kind === "error" ? "error" : ""}`}>
    {feedback?.kind === "loading" && <LoaderCircle size={15} className="motion-safe:animate-spin" aria-hidden="true" />}
    {feedback?.text}
  </p>;
}
