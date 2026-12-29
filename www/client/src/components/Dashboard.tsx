import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useTranslation } from "react-i18next";
import { useCookies } from 'react-cookie';
import SkipPreviousIcon from '@mui/icons-material/SkipPrevious';
import StopIcon from '@mui/icons-material/Stop';
import PlayArrowIcon from '@mui/icons-material/PlayArrow';
import PauseIcon from '@mui/icons-material/Pause';
import SkipNextIcon from '@mui/icons-material/SkipNext';
import FiberManualRecordIcon from '@mui/icons-material/FiberManualRecord';
import NotificationImportantIcon from '@mui/icons-material/NotificationImportant';
import useDepinusWebSocket, { DepinusInfoMessage } from '../custom-hooks/useDepinusWebsocket';
import { usePlaylistContext } from './playlist/PlaylistContext';

interface DashboardProps { }

const Dashboard: React.FC<DashboardProps> = () => {
    const { t } = useTranslation();
    const [cookies] = useCookies(['color']);
    const navigate = useNavigate();
    const [isStoppable, setIsStoppable] = useState(false);
    const [composer, setComposer] = useState('');
    const [composition, setComposition] = useState('');
    const [isPlayable, setIsPlayable] = useState(false);
    const [isPauseable, setIsPauseable] = useState(false);
    const [isRecordable, setIsRecordable] = useState(true);
    const [isRecording, setIsRecording] = useState(false);
    const [blink, setBlink] = useState(false);
    const [feedbackEnabled, setFeedbackEnabled] = useState(false);
    const [isFeedbackActive, setIsFeedbackActive] = useState(false);
    const [isSynchronized, setIsSynchronized] = useState(false);
    const { forwardable, backwardable, previousTrack, nextTrack } = usePlaylistContext();
    // while enabled, a loaded composition can be practiced instead of starting a recording
    const offerFeedback = feedbackEnabled && composition !== '' && !isRecording;

    const webSocket = useDepinusWebSocket({
        name: 'Dashboard',
        onInfoMessage: (message: DepinusInfoMessage) => {
            if (message.infoType === 'playState') {
                if (message.composition) {
                    setComposition(message.composition.name);
                    setComposer(message.composition.composerName);
                }
                if (message.isStoppable !== undefined) setIsStoppable(message.isStoppable);
                if (message.isPlayable !== undefined) setIsPlayable(message.isPlayable);
                if (message.isPauseable !== undefined) setIsPauseable(message.isPauseable);
                if (message.isRecordable !== undefined) setIsRecordable(message.isRecordable);
                if (message.isRecording !== undefined) setIsRecording(message.isRecording);
                if (message.isNegativeFeedbackActive !== undefined) setIsFeedbackActive(message.isNegativeFeedbackActive);
                if (message.isSynchronized !== undefined) setIsSynchronized(message.isSynchronized);
                if (message.recordingSaved) {
                    // Navigate to Archive view to show the saved recording
                    navigate('/Archive', { state: { selectComposer: 'Depinus' } });
                }
            } else if (message.infoType === 'midiPorts') {
                if (message.isRecordable !== undefined) setIsRecordable(message.isRecordable);
            } else if (message.infoType === 'settings') {
                if (message.negativeFeedbackEnabled !== undefined) setFeedbackEnabled(message.negativeFeedbackEnabled);
            }
        }
    });

    const handleStop = () => {
        webSocket.sendStopCommand();
    }

    const handlePlayPause = () => {
        if (isPauseable) {
            webSocket.sendPauseCommand();
        }
        else {
            webSocket.sendPlayCommand();
        }
    }

    React.useEffect(() => {
        let interval: NodeJS.Timeout | undefined;
        if (isRecording) {
            interval = setInterval(() => setBlink(b => !b), 500);
        } else {
            setBlink(false);
        }
        return () => { if (interval) clearInterval(interval); };
    }, [isRecording]);

    return (
        <div
            className='dashboard'
            style={{ '--media-active-color': cookies.color } as React.CSSProperties}
        >
            <button
                className="mediaButton"
                style={{ display: backwardable ? "inline-block" : "none" }}
                disabled={isFeedbackActive}
                onClick={previousTrack}
            >
                <SkipPreviousIcon fontSize="inherit" />
            </button>
            <button
                className="mediaButton"
                disabled={!isStoppable}
                onClick={handleStop}
            >
                <StopIcon fontSize="inherit" />
            </button>
            <button
                className="mediaButton"
                aria-label={offerFeedback ? t('Negative Feedback') as string : t('Recording') as string}
                disabled={!isRecordable || isFeedbackActive}
                style={{
                    color: isRecordable && !isFeedbackActive ? cookies.color : '#808080'
                }}
                onClick={() => offerFeedback
                    ? webSocket.sendNegativeFeedbackCommand()
                    : webSocket.sendRecordCommand()}
            >
                {offerFeedback
                    ? <NotificationImportantIcon fontSize="inherit" />
                    : <FiberManualRecordIcon fontSize="inherit" />}
            </button>
            <div
                style={isRecording ? {
                    backgroundColor: blink ? cookies.color : 'transparent',
                    borderRadius: '0.5rem',
                    padding: '0.5rem 1rem',
                    transition: 'background-color 0.2s'
                } : {}}
            >
                {isRecording ? (
                    <h1
                        style={{
                            color: blink ? '#fff' : cookies.color,
                            fontSize: '1.2rem',
                            fontWeight: 500,
                            letterSpacing: '0.5px',
                            margin: 0,
                            transition: 'color 0.2s'
                        }}
                    >
                        {t('Recording')}...
                    </h1>
                ) : isFeedbackActive ? (
                    <>
                        <h1 style={{ fontSize: '0.8rem', margin: 0 }}>{t('Negative Feedback')}</h1>
                        <h2 role="status" style={{ fontSize: '0.6rem', margin: 0, color: isSynchronized ? '#7CFC00' : '#ddd' }}>
                            {isSynchronized ? t('Synchronized') : t('Searching position...')}
                        </h2>
                    </>
                ) : (
                    <>
                        <h1 style={{ fontSize: '0.8rem', margin: 0 }}>&#8203;{composer}</h1>
                        <h2 style={{ fontSize: '0.6rem', margin: 0 }}>&#8203;{composition}</h2>
                    </>
                )}
            </div>
            <button
                className="mediaButton"
                disabled={!isPlayable && !isPauseable}
                onClick={handlePlayPause}
            >
                {isPauseable ? <PauseIcon fontSize="inherit" /> : <PlayArrowIcon fontSize="inherit" />}
            </button>
            <button
                className="mediaButton"
                style={{ display: forwardable ? "inline-block" : "none" }}
                disabled={isFeedbackActive}
                onClick={nextTrack}
            >
                <SkipNextIcon fontSize="inherit" />
            </button>
        </div>
    )
}

export default Dashboard;
