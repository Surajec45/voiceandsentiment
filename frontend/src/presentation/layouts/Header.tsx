import React from 'react';
import { useNavigate } from 'react-router-dom';
import { LogOut, Activity } from 'lucide-react';
import { useAppDispatch, useAppSelector } from '../../application/hooks';
import { logout } from '../../application/slices/authSlice';
import { Button } from '../components/Button';
import styles from './Header.module.css';

export const Header: React.FC = () => {
    const dispatch = useAppDispatch();
    const navigate = useNavigate();
    const { user } = useAppSelector((state) => state.auth);

    const handleLogout = () => {
        dispatch(logout());
        navigate('/login');
    };

    return (
        <header className={styles.header}>
            <div className={styles.container}>
                <div className={styles.logo} onClick={() => navigate('/')}>
                    <Activity className={styles.logoIcon} />
                    <h1>Voice & Sentiment</h1>
                </div>

                {user && (
                    <div className={styles.actions}>
                        <span className={styles.greeting}>Hello, {user}</span>
                        <Button variant="ghost" onClick={handleLogout} className={styles.logoutBtn}>
                            <LogOut size={18} />
                            Logout
                        </Button>
                    </div>
                )}
            </div>
        </header>
    );
};
