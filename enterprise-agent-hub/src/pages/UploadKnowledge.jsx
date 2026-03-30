import { useState } from "react";
import { UploadCloud, FileText, CheckCircle, AlertCircle, Loader2, Database, X } from "lucide-react";

export default function UploadKnowledge() {
  const [files, setFiles]     = useState([]);   // array of File objects
  const [status, setStatus]   = useState("idle"); // idle | uploading | done
  const [results, setResults] = useState([]);   // [{ name, success, message }]

  const handleFileChange = (e) => {
    if (e.target.files && e.target.files.length > 0) {
      setFiles(Array.from(e.target.files));
      setStatus("idle");
      setResults([]);
    }
  };

  const removeFile = (idx) =>
    setFiles(prev => prev.filter((_, i) => i !== idx));

  const handleUpload = async (e) => {
    e.preventDefault();
    if (files.length === 0) return;

    setStatus("uploading");
    setResults([]);

    const outcomes = [];

    for (const file of files) {
      const formData = new FormData();
      formData.append("file", file);

      try {
        const res  = await fetch("/api/admin/upload-knowledge", {
          method: "POST",
          body: formData,
          credentials: "include",
        });
        const data = await res.json();

        if (!res.ok) throw new Error(data.error || "Upload failed");
        outcomes.push({ name: file.name, success: true,  message: data.message });
      } catch (err) {
        outcomes.push({ name: file.name, success: false, message: err.message });
      }
    }

    setResults(outcomes);
    setStatus("done");
    setFiles([]);
  };

  const allOk    = results.length > 0 && results.every(r => r.success);
  const hasError = results.some(r => !r.success);

  return (
    <div className="max-w-2xl mx-auto">
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-slate-800 flex items-center gap-3">
          <div className="bg-indigo-600 p-2 rounded-lg">
            <Database className="w-6 h-6 text-white" />
          </div>
          Knowledge Base Ingestion
        </h1>
        <p className="text-slate-500 mt-2 ml-14">
          Upload one or more PDF / TXT files to train the AI. Each file is
          ingested separately into the vector store and immediately searchable.
        </p>
      </div>

      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-8">
        <form onSubmit={handleUpload} className="space-y-6">

          {/* Drop Zone */}
          <div className="border-2 border-dashed border-slate-300 rounded-xl p-10 text-center hover:bg-slate-50 transition-colors">
            <div className="w-16 h-16 bg-indigo-50 text-indigo-600 rounded-full flex items-center justify-center mx-auto mb-4">
              <UploadCloud className="w-8 h-8" />
            </div>
            <label htmlFor="file-upload" className="cursor-pointer">
              <span className="text-indigo-600 font-bold hover:underline">Click to upload</span>
              <span className="text-slate-500"> or drag and drop</span>
              <input
                id="file-upload"
                type="file"
                className="hidden"
                accept=".pdf,.txt"
                multiple
                onChange={handleFileChange}
              />
            </label>
            <p className="text-xs text-slate-400 mt-2">PDF or TXT · Max 10 MB each · Multiple files supported</p>
          </div>

          {/* Selected Files List */}
          {files.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">
                {files.length} file{files.length > 1 ? "s" : ""} selected
              </p>
              {files.map((f, i) => (
                <div
                  key={i}
                  className="flex items-center gap-3 p-3 bg-slate-50 rounded-lg border border-slate-200 animate-in fade-in slide-in-from-top-1"
                >
                  <FileText className="w-6 h-6 text-slate-400 shrink-0" />
                  <div className="flex-1 overflow-hidden">
                    <p className="font-medium text-slate-700 truncate text-sm">{f.name}</p>
                    <p className="text-xs text-slate-400">{(f.size / 1024).toFixed(1)} KB</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => removeFile(i)}
                    className="text-slate-400 hover:text-red-500 transition-colors"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              ))}
            </div>
          )}

          {/* Per-file Results */}
          {results.length > 0 && (
            <div className="space-y-2">
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wider">Results</p>
              {results.map((r, i) => (
                <div
                  key={i}
                  className={`p-3 rounded-lg flex items-start gap-3 text-sm border ${
                    r.success
                      ? "bg-green-50 text-green-700 border-green-100"
                      : "bg-red-50 text-red-700 border-red-100"
                  }`}
                >
                  {r.success
                    ? <CheckCircle className="w-4 h-4 mt-0.5 shrink-0" />
                    : <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" />}
                  <div>
                    <p className="font-medium truncate">{r.name}</p>
                    <p className="text-xs opacity-80">{r.message}</p>
                  </div>
                </div>
              ))}
            </div>
          )}

          <button
            type="submit"
            disabled={files.length === 0 || status === "uploading"}
            className="w-full bg-slate-900 text-white py-3 rounded-xl font-medium hover:bg-slate-800 disabled:opacity-50 disabled:cursor-not-allowed transition-all flex justify-center items-center gap-2"
          >
            {status === "uploading" ? (
              <>
                <Loader2 className="w-5 h-5 animate-spin" />
                Ingesting documents…
              </>
            ) : (
              `Ingest ${files.length > 1 ? `${files.length} Documents` : "Document"}`
            )}
          </button>
        </form>
      </div>
    </div>
  );
}