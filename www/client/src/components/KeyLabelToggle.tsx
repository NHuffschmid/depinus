import React, { useState } from 'react';
import Switch from 'react-switch';
import { useTranslation } from 'react-i18next';
import { useCookies } from 'react-cookie';
import SettingsRow from './SettingsRow';

const KeyLabelToggle: React.FC = () => {
    const { t } = useTranslation();
    const [cookies, setCookie] = useCookies(['keyLabels', 'color']);
    const [enabled, setEnabled] = useState<boolean>(cookies.keyLabels === 'true');

    const handleChange = (checked: boolean) => {
        setEnabled(checked);
        setCookie('keyLabels', String(checked), { path: '/', maxAge: 31536000 });
    };

    return (
        <SettingsRow label={t('Key labels')} htmlFor="key-labels-toggle">
            <Switch
                checked={enabled}
                onChange={handleChange}
                onColor={cookies.color ?? '#4a90d9'}
                offColor="#888"
                checkedIcon={false}
                uncheckedIcon={false}
                height={22}
                width={44}
                id="key-labels-toggle"
            />
        </SettingsRow>
    );
};

export default KeyLabelToggle;
