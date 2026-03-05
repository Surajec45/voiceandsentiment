"""
Example client code showing how to use the SSE notification system
"""

# Python Client Example
import requests
import sseclient

def submit_job_and_stream_updates(job_type="transcribe", **kwargs):
    """
    Submit a job and stream updates via SSE
    
    Example:
    -------
    # Check job status periodically while waiting for SSE
    response = requests.post("http://localhost:8000/api/v1/transcribe", files={...})
    job_id = response.json()["job_id"]
    
    # Stream updates
    stream_url = f"http://localhost:8000/api/v1/jobs/{job_id}/stream"
    client = sseclient.SSEClient(stream_url)
    
    for event in client:
        if event.event == 'message':
            data = json.loads(event.data)
            print(f"Status: {data['status']}")
            
            if data['status'] in ['completed', 'failed']:
                print(f"Job finished: {data}")
                break
    """
    pass


# JavaScript/TypeScript Client Example
"""
JavaScript Client:
------------------

const clientExample = `
async function submitAndListenToJob(audioFile) {
    // 1. Submit job
    const formData = new FormData();
    formData.append('audio_file', audioFile);
    
    const submitResponse = await fetch('/api/v1/transcribe', {
        method: 'POST',
        body: formData
    });
    
    const { job_id } = await submitResponse.json();
    console.log('Job submitted:', job_id);
    
    // 2. Stream updates via SSE
    const eventSource = new EventSource(\`/api/v1/jobs/\${job_id}/stream\`);
    
    eventSource.onmessage = (event) => {
        const notification = JSON.parse(event.data);
        console.log('Update:', notification);
        
        // Update UI with status
        updateJobStatus(notification.status);
        
        if (notification.status === 'completed') {
            console.log('Transcription:', notification.result?.text);
            updateResults(notification.result);
            eventSource.close();
        } else if (notification.status === 'failed') {
            console.error('Job failed:', notification.error);
            eventSource.close();
        }
    };
    
    eventSource.onerror = (error) => {
        console.error('Connection error:', error);
        eventSource.close();
    };
}
`;
"""


# cURL Example
"""
cURL Examples:
--------------

1. Submit a transcription job:
   curl -X POST -F "audio_file=@audio.mp3" \\
     http://localhost:8000/api/v1/transcribe

2. Stream job updates with SSE (using curl with --silent and without buffering):
   curl -N http://localhost:8000/api/v1/jobs/abc-123-def/stream

3. Submit sentiment analysis job:
   curl -X POST -H "Content-Type: application/json" \\
     -d '{"text":"This is awesome!"}' \\
     http://localhost:8000/api/v1/analyze-sentiment

4. Get job status (polling alternative):
   curl http://localhost:8000/api/v1/jobs/abc-123-def
"""
