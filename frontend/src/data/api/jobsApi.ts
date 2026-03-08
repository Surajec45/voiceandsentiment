import { apiSlice } from './apiSlice';
import type { Job } from '../../core/models/Job';

// List format from API payload
interface JobListItem {
    job_id: string;
    job_type: string;
    status: string;
    created_at: string;
    completed_at: string | null;
}

export const jobsApi = apiSlice.injectEndpoints({
    endpoints: (builder) => ({
        getJobs: builder.query<JobListItem[], void>({
            query: () => '/jobs',
            // Simple cache invalidation for the list when a new job is created
            providesTags: ['Jobs'],
        }),
        getJob: builder.query<Job, string>({
            query: (jobId) => `/jobs/${jobId}`,
            providesTags: (_result, _error, id) => [{ type: 'Job', id }],
        }),
        processAudio: builder.mutation<{ job_id: string; status: string; message: string }, FormData>({
            query: (formData) => ({
                url: '/process-audio',
                method: 'POST',
                body: formData,
            }),
            invalidatesTags: ['Jobs'],
        }),
    }),
    overrideExisting: false,
});

export const {
    useGetJobsQuery,
    useGetJobQuery,
    useProcessAudioMutation
} = jobsApi;
