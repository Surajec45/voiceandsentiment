import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useLoginMutation } from '../../data/api/authApi';
import { useAppDispatch } from '../../application/hooks';
import { setCredentials } from '../../application/slices/authSlice';
import { Card, CardContent, CardFooter } from '../components/Card';
import { Input } from '../components/Input';
import { Button } from '../components/Button';
import styles from './Auth.module.css';

export const Login: React.FC = () => {
    const [username, setUsername] = useState('');
    const [password, setPassword] = useState('');
    const [errorMsg, setErrorMsg] = useState('');

    const navigate = useNavigate();
    const dispatch = useAppDispatch();
    const [login, { isLoading }] = useLoginMutation();

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setErrorMsg('');
        try {
            const formData = new FormData();
            formData.append('username', username);
            formData.append('password', password);

            const response = await login(formData).unwrap();
            dispatch(setCredentials({ user: username, token: response.access_token }));
            navigate('/');
        } catch (err: any) {
            setErrorMsg(err.data?.detail || 'Login failed. Please check credentials.');
        }
    };

    return (
        <div className={styles.container}>
            <Card className={styles.card}>
                <CardContent>
                    <h2 className={styles.title}>Welcome Back</h2>
                    <p className={styles.subtitle}>Sign in to your account</p>

                    {errorMsg && <div className={styles.error}>{errorMsg}</div>}

                    <form onSubmit={handleSubmit} className={styles.form}>
                        <Input
                            label="Username"
                            type="text"
                            required
                            value={username}
                            onChange={(e) => setUsername(e.target.value)}
                        />
                        <Input
                            label="Password"
                            type="password"
                            required
                            value={password}
                            onChange={(e) => setPassword(e.target.value)}
                        />
                        <Button type="submit" fullWidth isLoading={isLoading}>
                            Sign In
                        </Button>
                    </form>
                </CardContent>
                <CardFooter className={styles.footer}>
                    Don't have an account? <Link to="/register" className={styles.link}>Register here</Link>
                </CardFooter>
            </Card>
        </div>
    );
};
