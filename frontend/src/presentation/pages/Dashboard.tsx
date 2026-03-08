import React from 'react';
import { useNavigate } from 'react-router-dom';
import { PlusCircle, Clock } from 'lucide-react';
import { useGetJobsQuery } from '../../data/api/jobsApi';
import { Button } from '../components/Button';
import { Card, CardContent } from '../components/Card';
import styles from './Dashboard.module.css';

export const Dashboard: React.FC = () => {
    const { data: jobs, isLoading, error } = useGetJobsQuery(undefined, {
        pollingInterval: 5000, // Poll every 5s to keep list fresh
    });
    const navigate = useNavigate();

    const formatDate = (dateString: string) => {
        const date = new Date(dateString);
        return new Intl.DateTimeFormat('en-US', {
            month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit'
        }).format(date);
    };

    if (isLoading) return <div>Loading jobs...</div>;
    if (error) return <div>Error loading jobs. Please try refreshing.</div>;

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
