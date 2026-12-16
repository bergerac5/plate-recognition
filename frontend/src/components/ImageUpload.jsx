import { useRef, useState } from "react";
import "./css/ImageUpload.css";

export default function ImageUpload({ onSelect, disabled }) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  return (
    <div
      className={`dropzone ${dragging ? "dragging" : ""}`}
      onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        if (e.dataTransfer.files[0]) onSelect(e.dataTransfer.files[0]);
      }}
    >
      <p>Drag a plate photo here, or</p>
      <button className="btn secondary" onClick={() => inputRef.current.click()} disabled={disabled}>
        Choose a file
      </button>
      <input
        ref={inputRef}
        type="file"
        accept="image/jpeg,image/png,image/webp"
        hidden
        onChange={(e) => {
          if (e.target.files[0]) onSelect(e.target.files[0]);
          e.target.value = ""; // lets the same file be picked again
        }}
      />
    </div>
  );
}