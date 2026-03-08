import React, { useState } from 'react';
import { useNavigate, Link } from 'react-router-dom';
import { useRegisterMutation } from '../../data/api/authApi';
import { Card, CardContent, CardFooter } from '../components/Card';
import { Input } from '../components/Input';
import { Button } from '../components/Button';
import styles from './Auth.module.css';

export const Register: React.FC = () => {
    const [username, setUsername] = useState('');
    const [password, setPassword] = useState('');
    const [confirmPassword, setConfirmPassword] = useState('');
    const [errorMsg, setErrorMsg] = useState('');

    const navigate = useNavigate();
    const [register, { isLoading }] = useRegisterMutation();

    const handleSubmit = async (e: React.FormEvent) => {
        e.preventDefault();
        setErrorMsg('');

        if (password !== confirmPassword) {
            setErrorMsg("Passwords don't match");
            return;
        }

        try {
            await register({ username, password }).unwrap();
            navigate('/login');
        } catch (err: any) {
            setErrorMsg(err.data?.detail || 'Registration failed. Username may exist.');
        }
    };

    return (
        <div className={styles.container}>
            <Card className={styles.card}>
                <CardContent>
                    <h2 className={styles.title}>Create Account</h2>
                    <p className={styles.subtitle}>Sign up for Voice & Sentiment</p>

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
                        <Input
                            label="Confirm Password"
                            type="password"
                            required
                            value={confirmPassword}
                            onChange={(e) => setConfirmPassword(e.target.value)}
                        />
                        <Button type="submit" fullWidth isLoading={isLoading}>
                            Register
                        </Button>
                    </form>
                </CardContent>
                <CardFooter className={styles.footer}>
                    Already have an account? <Link to="/login" className={styles.link}>Sign in here</Link>
                </CardFooter>
            </Card>
        </div>
    );
};
