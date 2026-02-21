/* ── Monaco 코드 에디터 ────────────────────────────────── */

import Editor from "@monaco-editor/react";

interface Props {
  value: string;
  onChange?: (value: string) => void;
  language?: string;
  height?: string | number;
  readOnly?: boolean;
}

export default function CodeEditor({
  value,
  onChange,
  language = "python",
  height = 300,
  readOnly = false,
}: Props) {
  return (
    <Editor
      height={height}
      language={language}
      value={value}
      onChange={(val) => onChange?.(val || "")}
      theme="vs-dark"
      options={{
        readOnly,
        minimap: { enabled: false },
        fontSize: 13,
        scrollBeyondLastLine: false,
        automaticLayout: true,
        tabSize: 4,
        wordWrap: "on",
      }}
    />
  );
}
