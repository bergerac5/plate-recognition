import { useEffect, useRef, useState } from "react";
import ReactCrop from "react-image-crop";
import "react-image-crop/dist/ReactCrop.css";
import { cropAndResize } from "../utils/image";
import "./css/ImageCropper.css";

export default function ImageCropper({ file, onConfirm, onCancel, onError }) {
  const imgRef = useRef(null);
  const [url, setUrl] = useState("");
  const [crop, setCrop] = useState();
  const [region, setRegion] = useState(null); // last finished selection, in percent
  const [working, setWorking] = useState(false);

  useEffect(() => {
    const objectUrl = URL.createObjectURL(file);
    setUrl(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [file]);

  const hasSelection = region && region.width > 1 && region.height > 1;

  const run = async (area) => {
    if (!imgRef.current) return;
    setWorking(true);
    try {
      onConfirm(await cropAndResize(imgRef.current, area));
    } catch (e) {
      onError(e.message);
      setWorking(false);
    }
  };

  return (
    <div className="cropper">
      <p className="hint">
        Drag a box tightly around the number plate. A close crop makes the text much easier to read.
      </p>

      <div className="cropper-stage">
        {url && (
          <ReactCrop
            crop={crop}
            onChange={(_pixels, percent) => setCrop(percent)}
            onComplete={(_pixels, percent) => setRegion(percent)}
            minWidth={30}
            minHeight={15}
            keepSelection
          >
            <img ref={imgRef} src={url} alt="Selected vehicle" />
          </ReactCrop>
        )}
      </div>

      <div className="row">
        <button className="btn primary" disabled={!hasSelection || working} onClick={() => run(region)}>
          {working ? "Preparing…" : "Scan selected area"}
        </button>
        <button className="btn secondary" disabled={working} onClick={() => run(null)}>
          Use full photo
        </button>
        <button className="btn ghost" disabled={working} onClick={onCancel}>
          Cancel
        </button>
      </div>
    </div>
  );
}