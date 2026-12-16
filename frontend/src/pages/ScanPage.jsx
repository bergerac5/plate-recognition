import { useEffect, useState } from "react";
import { useDispatch, useSelector } from "react-redux";
import CameraCapture from "../components/CameraCapture";
import ImagePreview from "../components/ImagePreview";
import ImageUpload from "../components/ImageUpload";
import PlateResult from "../components/PlateResult";
import ImageCropper from "../components/ImageCropper";
import { firstError, imageFileSchema } from "../schemas/plate";
import { resetScan, savePlate, scanFile } from "../store/scanSlice";
import { showToast } from "../store/toastSlice";
import "./css/ScanPage.css";

export default function ScanPage() {
  const dispatch = useDispatch();
  const { previewUrl, scan, status, saving } = useSelector((s) => s.scan);
  const [tab, setTab] = useState("camera");
  const loading = status === "scanning";
  const [pendingFile, setPendingFile] = useState(null);

  useEffect(() => {
    return () => {
      dispatch(resetScan());
    };
  }, [dispatch]);

  // validate first, then show the crop step instead of scanning straight away
  const choose = (file) => {
    const check = imageFileSchema.safeParse(file);
    if (!check.success) return dispatch(showToast("error", firstError(check)));
    setPendingFile(file);
  };

  const confirmCrop = (file) => {
    setPendingFile(null);
    dispatch(scanFile(file));
  };

  const handleCopy = async (text) => {
    try {
      await navigator.clipboard.writeText(text);
      dispatch(showToast("success", "Copied to clipboard"));
    } catch {
      dispatch(
        showToast(
          "error",
          "Could not copy. Select the text and copy it manually.",
        ),
      );
    }
  };

  return (
    <div className="narrow">
      <div>
        <p className="intro">
          Take or upload a photo of a number plate and get the text.
        </p>

        {!previewUrl && !pendingFile && (
          <section className="card">
            <div className="tabs">
              <button
                className={tab === "camera" ? "active" : ""}
                onClick={() => setTab("camera")}
              >
                Camera
              </button>
              <button
                className={tab === "upload" ? "active" : ""}
                onClick={() => setTab("upload")}
              >
                Upload
              </button>
            </div>
            {tab === "camera" ? (
              <CameraCapture
                onCapture={choose}
                onError={(msg) => dispatch(showToast("error", msg))}
                disabled={loading}
              />
            ) : (
              <ImageUpload onSelect={choose} disabled={loading} />
            )}
          </section>
        )}

        {pendingFile && (
          <section className="card">
            <ImageCropper
              file={pendingFile}
              onConfirm={confirmCrop}
              onCancel={() => setPendingFile(null)}
              onError={(msg) => dispatch(showToast("error", msg))}
            />
          </section>
        )}

        {previewUrl && (
          <section className="card">
            <ImagePreview
              src={previewUrl}
              loading={loading}
              onRetake={() => dispatch(resetScan())}
            />
            {scan && (
              <PlateResult
                scan={scan}
                onSave={(text) => dispatch(savePlate(text))}
                onCopy={handleCopy}
                saving={saving}
              />
            )}
          </section>
        )}
      </div>
      
    </div>
  );
}
