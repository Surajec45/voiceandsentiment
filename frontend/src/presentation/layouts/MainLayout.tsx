import React from 'react';
import { Outlet } from 'react-router-dom';
import { Header } from './Header';
import styles from './MainLayout.module.css';

export const MainLayout: React.FC = () => {
    return (
        <div className={styles.layout}>
            <Header />
            <main className={styles.main}>
                <div className={styles.container}>
                    <Outlet />
                </div>
            </main>
        </div>
    );
};
