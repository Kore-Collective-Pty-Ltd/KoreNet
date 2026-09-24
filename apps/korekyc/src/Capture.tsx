import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { Camera as CameraIcon, Upload, X, RotateCcw, Check, Video } from 'lucide-react';
import { Capacitor, registerPlugin } from '@capacitor/core';
import { App } from '@capacitor/app';
import { Camera, CameraDirection, CameraResultType, CameraSource } from '@capacitor/camera';
import { Filesystem } from '@capacitor/filesystem';
import { api, ApiError } from './client';
import type { CaseRecord, EvidenceKind } from './types';

export const evidenceLabels: Record<EvidenceKind, string> = {
  identity_front: 'Identity document', identity_back: 'Identity document reverse', address: 'Proof of address', selfie: 'Selfie',
};

const CapturePrivacy = registerPlugin<{
  beginCapture(): Promise<{ captureId: string }>;
  endCapture(options: { captureId: string }): Promise<void>;
}>('CapturePrivacy');
let nativeCaptureInFlight = false;

export function Capture({ kind, record, busy, disabled, upload, fail }: {
  kind: EvidenceKind; record: CaseRecord | null; busy: boolean; disabled: boolean;
  upload: (kind: EvidenceKind, blob: Blob) => Promise<boolean>; fail: (error: unknown) => void;
}) {
  const [preview, setPreview] = useState('');
  const [pending, setPending] = useState<Blob | null>(null);
  const [cameraOpen, setCameraOpen] = useState(false);
  const [capturing, setCapturing] = useState(false);
  const video = useRef<HTMLVideoElement>(null);
  const stream = useRef<MediaStream | null>(null);
  const selection = useRef<HTMLInputElement>(null);
  const dialog = useRef<HTMLDialogElement>(null);
  const closeButton = useRef<HTMLButtonElement>(null);
  const mounted = useRef(false);
  const authorized = useRef(!disabled);
  const operation = useRef(0);
  const nativeInFlight = useRef(false);
  const reporting = useRef(fail);
  authorized.current = !disabled;
  reporting.current = fail;
  const saved = record?.evidence.find(item => item.kind === kind);

  function stopCamera() {
    stream.current?.getTracks().forEach(track => track.stop());
    stream.current = null;
    if (video.current) video.current.srcObject = null;
  }

  function closeCamera() {
    operation.current++;
    stopCamera();
    setCameraOpen(false);
    setCapturing(false);
  }

  useLayoutEffect(() => {
    mounted.current = true;
    return () => { mounted.current = false; operation.current++; stopCamera(); };
  }, []);

  useLayoutEffect(() => {
    if (disabled) { closeCamera(); setPending(null); }
  }, [disabled]);

  useEffect(() => {
    const background = () => {
      stopCamera();
      if (!nativeInFlight.current) operation.current++;
      if (mounted.current) { setCameraOpen(false); setPending(null); setCapturing(false); }
    };
    const visibility = () => { if (document.hidden) background(); };
    document.addEventListener('visibilitychange', visibility);
    const listener = Capacitor.isNativePlatform()
      ? App.addListener('appStateChange', ({ isActive }) => { if (!isActive) background(); }) : null;
    if (listener) void listener.catch(error => reporting.current(error));
    return () => {
      document.removeEventListener('visibilitychange', visibility);
      if (listener) void listener.then(handle => handle.remove()).catch(error => reporting.current(error));
    };
  }, []);

  useEffect(() => {
    if (!cameraOpen || !dialog.current) return;
    const modal = dialog.current;
    const previousFocus = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    modal.showModal();
    closeButton.current?.focus();
    return () => {
      modal.close();
      if (previousFocus?.isConnected && !previousFocus.matches(':disabled')) previousFocus.focus();
    };
  }, [cameraOpen]);

  useEffect(() => {
    let active = true;
    let objectUrl = '';
    setPreview('');
    const load = async () => {
      try {
        const image = pending || (saved && record
          ? await api<Blob>(`/api/cases/${record.id}/evidence/${saved.id}`) : null);
        if (image && active) { objectUrl = URL.createObjectURL(image); setPreview(objectUrl); }
      } catch (error) { if (active) fail(error); }
    };
    void load();
    return () => { active = false; if (objectUrl) URL.revokeObjectURL(objectUrl); };
  }, [pending, saved?.id, record?.id]);

  useEffect(() => {
    if (!cameraOpen || disabled || document.hidden) return;
    let active = true;
    void navigator.mediaDevices.getUserMedia({ audio: false, video: {
      facingMode: kind === 'selfie' ? 'user' : 'environment', width: { ideal: 1280 }, height: { ideal: 960 },
    } }).then(media => {
      if (!active) { media.getTracks().forEach(track => track.stop()); return; }
      stream.current = media;
      if (video.current) video.current.srcObject = media;
    }).catch(error => { if (active && mounted.current) { closeCamera(); reporting.current(error); } });
    return () => { active = false; stopCamera(); };
  }, [cameraOpen, kind, disabled]);

  function accept(blob: Blob) {
    if (!mounted.current || !authorized.current || document.hidden) return;
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(blob.type)) { fail(new ApiError('jpeg_png_or_webp_required')); return; }
    if (blob.size > 8 * 1024 * 1024) { fail(new ApiError('image_exceeds_8mb')); return; }
    setPending(blob);
  }

  async function openCamera() {
    if (disabled || busy || capturing || nativeCaptureInFlight) return;
    if (!Capacitor.isNativePlatform()) {
      if (!navigator.mediaDevices?.getUserMedia) { fail(new ApiError('camera_requires_https_and_permission')); return; }
      setCameraOpen(true);
      return;
    }
    nativeCaptureInFlight = true;
    nativeInFlight.current = true;
    setCapturing(true);
    const generation = ++operation.current;
    let captureId: string | undefined;
    let path: string | undefined;
    let image: Blob | undefined;
    let captureError: unknown;
    try {
      if (Capacitor.getPlatform() === 'android') ({ captureId } = await CapturePrivacy.beginCapture());
      if (!mounted.current || !authorized.current || generation !== operation.current) return;
      const photo = await Camera.getPhoto({ source: CameraSource.Camera, resultType: CameraResultType.Uri,
        direction: kind === 'selfie' ? CameraDirection.Front : CameraDirection.Rear,
        quality: 90, width: 1600, height: 1600, saveToGallery: false, correctOrientation: true });
      path = photo.path;
      if (!mounted.current || !authorized.current || generation !== operation.current) return;
      if (!photo.webPath) throw new ApiError('camera_capture_failed');
      const response = await fetch(photo.webPath);
      if (!response.ok) throw new ApiError('camera_capture_failed');
      image = await response.blob();
    } catch (error) { captureError = error; }
    finally {
      try {
        if (path && Capacitor.getPlatform() !== 'android') await Filesystem.deleteFile({ path });
      } catch { captureError = new ApiError('camera_temporary_file_cleanup_failed'); }
      try {
        if (captureId) await CapturePrivacy.endCapture({ captureId });
      } catch { captureError = new ApiError('camera_temporary_file_cleanup_failed'); }
      nativeCaptureInFlight = false;
      nativeInFlight.current = false;
      if (mounted.current) setCapturing(false);
      if (captureError) reporting.current(captureError);
    }
    if (!image || captureError || !mounted.current || !authorized.current || generation !== operation.current) return;
    try {
      const { isActive } = await App.getState();
      if (isActive && generation === operation.current) accept(image);
    } catch (error) { if (mounted.current) reporting.current(error); }
  }

  async function capture() {
    const element = video.current;
    if (!element?.videoWidth || disabled || busy || capturing || !cameraOpen || document.hidden) return;
    const generation = operation.current;
    setCapturing(true);
    try {
      const canvas = document.createElement('canvas');
      canvas.width = element.videoWidth;
      canvas.height = element.videoHeight;
      const context = canvas.getContext('2d');
      if (!context) throw new ApiError('camera_capture_failed');
      context.drawImage(element, 0, 0);
      const blob = await new Promise<Blob | null>(resolve => canvas.toBlob(resolve, 'image/jpeg', 0.9));
      if (!mounted.current || generation !== operation.current || !authorized.current) return;
      if (!blob) throw new ApiError('camera_capture_failed');
      accept(blob);
      closeCamera();
    } catch (error) { if (mounted.current && generation === operation.current) reporting.current(error); }
    finally { if (mounted.current && generation === operation.current) setCapturing(false); }
  }

  return <article className="evidence-item">
    <div className={`image-frame ${kind === 'selfie' ? 'portrait' : ''}`}>
      {preview ? <img src={preview} alt={`${evidenceLabels[kind]} preview`} /> : <CameraIcon size={32} strokeWidth={1.25} aria-hidden="true" />}
      {saved && !pending && <span className="image-status"><Check size={14} /> Received</span>}
    </div>
    <div className="evidence-title"><h3>{evidenceLabels[kind]}</h3><span className="meta">{pending ? 'Not uploaded' : saved ? 'Not verified' : 'Required'}</span></div>
    <input ref={selection} type="file" accept="image/jpeg,image/png,image/webp" className="visually-hidden"
      aria-label={`Choose ${evidenceLabels[kind].toLowerCase()}`} disabled={disabled || busy}
      onChange={event => { const file = event.target.files?.[0]; if (file) accept(file); event.target.value = ''; }} />
    <div className="button-row">
      <button type="button" className="secondary" disabled={disabled || busy || capturing} onClick={() => void openCamera()}><CameraIcon size={16} /> Camera</button>
      <button type="button" className="icon-button" title={`Upload ${evidenceLabels[kind].toLowerCase()}`} aria-label={`Upload ${evidenceLabels[kind].toLowerCase()}`}
        disabled={disabled || busy} onClick={() => selection.current?.click()}><Upload size={18} /></button>
      {pending && <>
        <button type="button" className="primary compact" disabled={disabled || busy} onClick={async () => {
          if (await upload(kind, pending) && mounted.current) setPending(null);
        }}><Check size={16} /> {busy ? 'Sending' : 'Use photo'}</button>
        <button type="button" className="icon-button" title="Discard photo" aria-label="Discard photo" disabled={busy} onClick={() => setPending(null)}><RotateCcw size={16} /></button>
      </>}
    </div>
    {cameraOpen && <dialog ref={dialog} aria-modal="true" aria-label={`Capture ${evidenceLabels[kind].toLowerCase()}`} className="camera-dialog"
      onCancel={event => { event.preventDefault(); closeCamera(); }}>
      <div className="section-heading"><h2>{evidenceLabels[kind]}</h2><button ref={closeButton} type="button" className="icon-button" title="Close camera" aria-label="Close camera" onClick={closeCamera}><X /></button></div>
      <video ref={video} autoPlay playsInline muted aria-label="Live camera preview" />
      <button type="button" className="primary" disabled={capturing} onClick={() => void capture()}><Video size={18} /> Capture photo</button>
    </dialog>}
  </article>;
}