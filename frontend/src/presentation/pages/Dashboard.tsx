import React, { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { PlusCircle, Clock } from 'lucide-react';
import { useGetJobsQuery, jobsApi } from '../../data/api/jobsApi';
import { useAppSelector, useAppDispatch } from '../../application/hooks';
import { Button } from '../components/Button';
import { Card, CardContent } from '../components/Card';
import styles from './Dashboard.module.css';

export const Dashboard: React.FC = () => {
    const { data: jobs, isLoading, error } = useGetJobsQuery();
    const { token } = useAppSelector(state => state.auth);
    const dispatch = useAppDispatch();
    const navigate = useNavigate();

    useEffect(() => {
        if (!token) return;

        // Open SSE connection for batched user-level notifications
        const eventSource = new EventSource(
            `${window.location.protocol}//${window.location.hostname}:8000/api/v1/notifications/user-stream?token=${token}`
        );

        eventSource.onmessage = (event) => {
            try {
                const data = JSON.parse(event.data);
                if (data.events) {
                    // Invalidate jobs list cache
                    dispatch(jobsApi.util.invalidateTags(['Jobs']));

                    // ALSO invalidate specific jobs that were in the batch!
                    data.events.forEach((evt: any) => {
                        if (evt.job_id) {
                            dispatch(jobsApi.util.invalidateTags([{ type: 'Job', id: evt.job_id }]));
                        }
                    });
                }
            } catch (err) {
                console.error("Failed to parse batch SSE data", err);
            }
        };

        eventSource.onerror = () => {
            console.error("Dashboard SSE stream error, reconnecting...");
        };

        return () => {
            eventSource.close();
        };
    }, [token, dispatch]);

    const formatDate = (dateString: string) => {
        const date = new Date(dateString);
        return new Intl.DateTimeFormat('en-US', {
            month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit'
        }).format(date);
    };

    if (isLoading) return <div>Loading jobs...</div>;
    if (error) {
        let errMsg = "Unknown error";
        if ('status' in error) {
            errMsg = `API Error ${error.status}: ${JSON.stringify(error.data)}`;
        } else if ('message' in error) {
            errMsg = `Network Error: ${error.message}`;
        }
        return (
            <div style={{ padding: '2rem', color: 'red', maxWidth: '600px', margin: '0 auto' }}>
                <h3>Error loading jobs</h3>
                <pre style={{ background: '#f8d7da', padding: '1rem', borderRadius: '4px', whiteSpace: 'pre-wrap' }}>
                    {errMsg}
                </pre>
                <p>Please try refreshing or check your connection.</p>
                <Button onClick={() => window.location.reload()} style={{ marginTop: '1rem' }}>Refresh</Button>
            </div>
        );
    }

    return (
        <div className={styles.container}>
            <div className={styles.header}>
                <h2 className={styles.title}>Your Jobs</h2>
                <Button onClick={() => navigate('/new')}>
                    <PlusCircle size={18} />
                    New Job
                </Button>
            </div>

            {!jobs || jobs.length === 0 ? (
                <div className={styles.emptyState}>
                    <p>You haven't submitted any audio processing jobs yet.</p>
                    <Button variant="outline" onClick={() => navigate('/new')} style={{ marginTop: '1rem' }}>
                        Create your first job
                    </Button>
                </div>
            ) : (
                <div className={styles.list}>
                    {jobs.map((job) => (
                        <Card
                            key={job.job_id}
                            className={styles.jobCard}
                            onClick={() => navigate(`/jobs/${job.job_id}`)}
                        >
                            <CardContent>
                                <div className={styles.jobHeader}>
                                    <span className={styles.jobType}>
                                        {job.job_type.replace('_', ' ')}
                                    </span>
                                    <span className={`${styles.statusBadge} ${styles[`status-${job.status}`]}`}>
                                        {job.status}
                                    </span>
                                </div>
                                <div className={styles.jobDate}>
                                    <Clock size={14} />
                                    {formatDate(job.created_at)}
                                </div>
                            </CardContent>
                        </Card>
                    ))}
                </div>
            )}
        </div>
    );
};
