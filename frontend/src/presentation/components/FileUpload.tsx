import React, { useRef, useState } from 'react';
import { UploadCloud, FileAudio, X } from 'lucide-react';
import styles from './FileUpload.module.css';

interface FileUploadProps {
    onFileSelect: (file: File | null) => void;
    accept?: string;
    label?: string;
}

export const FileUpload: React.FC<FileUploadProps> = ({
    onFileSelect,
    accept = "audio/*",
    label = "Upload Audio File"
}) => {
    const [dragActive, setDragActive] = useState(false);
    const [selectedFile, setSelectedFile] = useState<File | null>(null);
    const inputRef = useRef<HTMLInputElement>(null);

    const handleDrag = (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        if (e.type === "dragenter" || e.type === "dragover") {
            setDragActive(true);
        } else if (e.type === "dragleave") {
            setDragActive(false);
        }
    };

    const handleDrop = (e: React.DragEvent) => {
        e.preventDefault();
        e.stopPropagation();
        setDragActive(false);
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            handleFile(e.dataTransfer.files[0]);
        }
    };

    const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
        e.preventDefault();
        if (e.target.files && e.target.files[0]) {
            handleFile(e.target.files[0]);
        }
    };

    const handleFile = (file: File) => {
        setSelectedFile(file);
        onFileSelect(file);
    };

    const clearFile = (e: React.MouseEvent) => {
        e.stopPropagation();
        setSelectedFile(null);
        onFileSelect(null);
        if (inputRef.current) inputRef.current.value = "";
    };

    return (
        <div className={styles.container}>
            {label && <label className={styles.label}>{label}</label>}

            <div
                className={`${styles.dropZone} ${dragActive ? styles.active : ''} ${selectedFile ? styles.hasFile : ''}`}
                onDragEnter={handleDrag}
                onDragLeave={handleDrag}
                onDragOver={handleDrag}
                onDrop={handleDrop}
                onClick={() => inputRef.current?.click()}
            >
                <input
                    ref={inputRef}
                    type="file"
                    accept={accept}
                    onChange={handleChange}
                    className={styles.hiddenInput}
                />

                {selectedFile ? (
                    <div className={styles.fileInfo}>
                        <FileAudio className={styles.icon} size={32} />
                        <div className={styles.details}>
                            <p className={styles.fileName}>{selectedFile.name}</p>
                            <p className={styles.fileSize}>{(selectedFile.size / (1024 * 1024)).toFixed(2)} MB</p>
                        </div>
                        <button type="button" onClick={clearFile} className={styles.clearBtn} aria-label="Remove file">
                            <X size={20} />
                        </button>
                    </div>
                ) : (
                    <div className={styles.placeholder}>
                        <UploadCloud className={styles.uploadIcon} size={48} />
                        <p><strong>Click to upload</strong> or drag and drop</p>
                        <p className={styles.hint}>WAV, MP3, FLAC, M4A up to 25MB</p>
                    </div>
                )}
            </div>
        </div>
    );
};
