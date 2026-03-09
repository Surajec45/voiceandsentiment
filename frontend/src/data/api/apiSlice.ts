import { createApi, fetchBaseQuery } from '@reduxjs/toolkit/query/react';
import type { RootState } from '../../application/store';

// Define our base RTK Query API instance
export const apiSlice = createApi({
    reducerPath: 'api', // Mount point in Redux store
    baseQuery: fetchBaseQuery({
        baseUrl: 'http://localhost:8000/api/v1',
        prepareHeaders: (headers, { getState }) => {
            // Automatically attach the Bearer token to all requests if it exists
            const token = (getState() as RootState).auth.token;
            if (token) {
                headers.set('Authorization', `Bearer ${token}`);
            }
            return headers;
        },
    }),
    tagTypes: ['Jobs', 'Job'],
    endpoints: () => ({}), // Endpoints will be injected from other files
});
