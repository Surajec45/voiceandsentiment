import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileText, SmilePlus, Layers } from 'lucide-react';
import { useProcessAudioMutation } from '../../data/api/jobsApi';
import { FileUpload } from '../components/FileUpload';
import { Card, CardContent } from '../components/Card';
import styles from './NewJob.module.css';

export const NewJob: React.FC = () => {
    const [file, setFile] = useState<File | null>(null);
    const [errorMsg, setErrorMsg] = useState('');

    const navigate = useNavigate();
    const [processAudio, { isLoading }] = useProcessAudioMutation();

    const handleSubmit = async (tasks: string) => {
        if (!file) {
            setErrorMsg('Please select an audio file first.');
            return;
        }

        setErrorMsg('');

        try {
            const formData = new FormData();
            formData.append('audio_file', file);
            formData.append('tasks', tasks);

            const response = await processAudio(formData).unwrap();

            // Redirect to job detail page to watch real-time progress
            navigate(`/jobs/${response.job_id}`);

        } catch (err: any) {
            setErrorMsg(err.data?.detail || 'Failed to submit job. Please try again.');
        }
    };

    return (
        <div className={styles.container}>
            <div className={styles.header}>
                <h2 className={styles.title}>Submit New Audio</h2>
                <p className={styles.subtitle}>Upload an audio file and choose how you want to process it.</p>
            </div>

            <Card className={styles.card}>
                <CardContent>
                    <FileUpload
                        onFileSelect={setFile}
                        label="Source Audio File"
                        accept=".wav,.mp3,.m4a,.flac"
                    />

                    {errorMsg && <div className={styles.error}>{errorMsg}</div>}

                    <div className={styles.optionsSection}>
                        <h3 className={styles.optionsTitle}>Processing Options</h3>

                        <div className={styles.buttonsGrid}>
                            <button
                                className={styles.optionBtn}
                                onClick={() => handleSubmit('transcribe')}
                                disabled={!file || isLoading}
                            >
                                <div className={styles.iconWrapper}>
                                    <FileText size={32} />
                                </div>
                                <span className={styles.optionTitle}>Transcript</span>
                                <span className={styles.optionDesc}>Get text from speech</span>
                            </button>

                            <button
                                className={styles.optionBtn}
                                onClick={() => handleSubmit('transcribe,sentiment')}
                                disabled={!file || isLoading}
                            >
                                <div className={styles.iconWrapper}>
                                    <Layers size={32} />
                                </div>
                                <span className={styles.optionTitle}>Transcript & Sentiment</span>
                                <span className={styles.optionDesc}>Text + emotional analysis</span>
                            </button>

                            <button
                                className={styles.optionBtn}
                                onClick={() => handleSubmit('sentiment')}
                                disabled={!file || isLoading}
                            >
                                <div className={styles.iconWrapper}>
                                    <SmilePlus size={32} />
                                </div>
                                <span className={styles.optionTitle}>Sentiment Only</span>
                                <span className={styles.optionDesc}>Just the emotional analysis</span>
                            </button>
                        </div>
                    </div>
                </CardContent>
            </Card>
        </div>
    );
};
