import React, { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { ArrowLeft, Loader2, CheckCircle, XCircle } from 'lucide-react';
import { useGetJobQuery } from '../../data/api/jobsApi';
import { useAppSelector } from '../../application/hooks';
import type { Job } from '../../core/models/Job';
import { Button } from '../components/Button';
import { Card, CardContent } from '../components/Card';
import styles from './JobDetail.module.css';

export const JobDetail: React.FC = () => {
    const { jobId } = useParams<{ jobId: string }>();
    const navigate = useNavigate();
    const { token } = useAppSelector(state => state.auth);

    const { data: initialJob, isLoading, error } = useGetJobQuery(jobId!);
    const [liveJob, setLiveJob] = useState<Job | null>(null);

    const job = liveJob || initialJob;

    useEffect(() => {
        if (!jobId || !token) return;

        // Open SSE connection for real-time updates
        const eventSource = new EventSource(
            `${window.location.protocol}//${window.location.hostname}:8000/api/v1/jobs/${jobId}/stream?token=${token}`
        );

        eventSource.onmessage = (event) => {
            try {
                const updatedJob = JSON.parse(event.data);
                if (updatedJob.status === 'connected') return;

                console.log(`Job update received: ${updatedJob.status}`);
                setLiveJob((prev) => {
                    const base = prev || initialJob;
                    if (!base) return updatedJob as Job;
                    return {
                        ...base,
                        ...updatedJob
                    } as Job;
                });

                if (updatedJob.status === 'completed' || updatedJob.status === 'failed') {
                    eventSource.close();
                }
            } catch (err) {
                console.error("Failed to parse SSE data", err);
            }
        };

        eventSource.onerror = () => {
            eventSource.close();
        };

        return () => {
            eventSource.close();
        };
    }, [jobId, token]);

    if (isLoading) return <div>Loading job details...</div>;
    if (error || !job) return <div>Error loading job.</div>;

    const isProcessing = job.status !== 'completed' && job.status !== 'failed';

    const getSentimentBadgeClass = (label: string) => {
        const l = label.toLowerCase();
        if (l.includes('pos')) return styles['badge-positive'];
        if (l.includes('neg')) return styles['badge-negative'];
        return styles['badge-neutral'];
    };

    const getSentimentColor = (label: string) => {
        const l = label.toLowerCase();
        if (l.includes('pos')) return 'var(--success)';
        if (l.includes('neg')) return 'var(--error)';
        return 'var(--warning)';
    };

    return (
        <div className={styles.container}>
            <div className={styles.header}>
                <Button variant="ghost" onClick={() => navigate('/')} className={styles.backBtn}>
                    <ArrowLeft size={18} />
                    Back to Dashboard
                </Button>
            </div>

            {isProcessing && (
                <Card className={styles.statusCard}>
                    <CardContent>
                        <div className={styles.loader}>
                            <Loader2 size={48} className={styles.spinner} />
                            <h3 className={styles.statusText}>
                                {job.status === 'queued' ? 'Queued' : 'Processing'}...
                            </h3>
                            <p>We are analyzing your audio. This page will update automatically when finished.</p>
                        </div>
                    </CardContent>
                </Card>
            )}

            {job.status === 'failed' && (
                <Card className={styles.statusCard}>
                    <CardContent>
                        <div className={styles.loader} style={{ color: 'var(--error)' }}>
                            <XCircle size={48} />
                            <h3 className={styles.statusText}>Processing Failed</h3>
                            <p>{job.error || 'An unexpected error occurred during processing.'}</p>
                        </div>
                    </CardContent>
                </Card>
            )}

            {job.status === 'completed' && job.result && (
                <>
                    <Card>
                        <CardContent>
                            <div className={styles.metaGrid}>
                                <div className={styles.metaItem}>
                                    <div className={styles.metaLabel}>Status</div>
                                    <div className={styles.metaValue} style={{ color: 'var(--success)', display: 'flex', alignItems: 'center', gap: '0.25rem' }}>
                                        <CheckCircle size={16} /> Completed
                                    </div>
                                </div>
                                {job.processing_time_ms && (
                                    <div className={styles.metaItem}>
                                        <div className={styles.metaLabel}>Processing Time</div>
                                        <div className={styles.metaValue}>{(job.processing_time_ms / 1000).toFixed(2)}s</div>
                                    </div>
                                )}
                                {job.result.transcription?.language && (
                                    <div className={styles.metaItem}>
                                        <div className={styles.metaLabel}>Detected Language</div>
                                        <div className={styles.metaValue}>{job.result.transcription.language}</div>
                                    </div>
                                )}
                            </div>
                        </CardContent>
                    </Card>

                    {job.result.sentiment && (
                        <div className={styles.resultsSection}>
                            <h3 className={styles.sectionTitle}>Emotion Analysis</h3>
                            <Card>
                                <CardContent>
                                    <div className={styles.sentimentDisplay}>
                                        <span className={`${styles.sentimentBadge} ${getSentimentBadgeClass(job.result.sentiment.label)}`}>
                                            {job.result.sentiment.label}
                                        </span>
                                        <div className={styles.scoreBar}>
                                            <div
                                                className={styles.scoreFill}
                                                style={{
                                                    width: `${Math.round(job.result.sentiment.score * 100)}%`,
                                                    backgroundColor: getSentimentColor(job.result.sentiment.label)
                                                }}
                                            />
                                        </div>
                                        <span style={{ fontWeight: 600 }}>{Math.round(job.result.sentiment.score * 100)}% confidence</span>
                                    </div>
                                </CardContent>
                            </Card>
                        </div>
                    )}

                    {job.result.transcription && (
                        <div className={styles.resultsSection}>
                            <h3 className={styles.sectionTitle}>Transcription</h3>
                            <Card>
                                <CardContent>
                                    <div className={styles.transcriptionText}>
                                        {job.result.transcription.text}
                                    </div>
                                </CardContent>
                            </Card>
                        </div>
                    )}
                </>
            )}
        </div>
    );
};
