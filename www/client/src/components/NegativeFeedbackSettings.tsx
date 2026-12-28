import React, { useState } from 'react';
import Switch from 'react-switch';
import { useTranslation } from 'react-i18next';
import { useCookies } from 'react-cookie';
import useDepinusWebSocket, { DepinusInfoMessage } from '../custom-hooks/useDepinusWebsocket';
import SettingsSlider from './SettingsSlider';

const NegativeFeedbackSettings: React.FC = () => {
    const { t } = useTranslation();
    const [cookies] = useCookies(['color']);
    const [enabled, setEnabled] = useState<boolean>(false);

    const webSocket = useDepinusWebSocket({
        name: 'NegativeFeedbackSettings',
        onInfoMessage: (message: DepinusInfoMessage) => {
            if (message.infoType === 'settings' && message.negativeFeedbackEnabled !== undefined) {
                setEnabled(message.negativeFeedbackEnabled);
            }
        }
    });

    const handleChange = (checked: boolean) => {
        setEnabled(checked);
        webSocket.sendSettingsCommand('negativeFeedbackEnabled', checked);
    };

    return (
        <React.Fragment>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '0.5rem' }}>
                <label htmlFor="negative-feedback-toggle" style={{ cursor: 'pointer' }}>
                    {t('Negative Feedback')}:
                </label>
                <Switch
                    checked={enabled}
                    onChange={handleChange}
                    onColor={cookies.color ?? '#4a90d9'}
                    offColor="#888"
                    checkedIcon={false}
                    uncheckedIcon={false}
                    height={22}
                    width={44}
                    id="negative-feedback-toggle"
                />
            </div>
            <SettingsSlider
                title={t('Error tone volume')}
                min={10}
                max={100}
                defaultValue={90}
                websocketCommand={'negativeFeedbackVolume'}
                descriptionLeft={<img src='../../images/pianissimo.png' title='silent' alt='silent' height='30px' />}
                descriptionRight={<img src='../../images/fortissimo.png' title='loud' alt='loud' height='30px' />}
            />
        </React.Fragment>
    );
};

export default NegativeFeedbackSettings;
