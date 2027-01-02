/* Single utterance, 16 kHz PCM on stdin. Never pass audio in argv or files. */
#include <sherpa-onnx/c-api/c-api.h>
#include <stdio.h>
#include <string.h>

#define LIMIT (16000 * 20)
static float pcm[LIMIT];

int main(void){
    SherpaOnnxOfflineRecognizerConfig cfg={0};
    cfg.feat_config.sample_rate=16000;
    cfg.feat_config.feature_dim=80;
    cfg.model_config.tokens="tokens.txt";
    cfg.model_config.sense_voice.model="model.int8.onnx";
    cfg.model_config.sense_voice.language="auto";
    cfg.model_config.sense_voice.use_itn=1;
    cfg.model_config.num_threads=3;
    cfg.model_config.provider="cpu";
    cfg.decoding_method="greedy_search";
    const SherpaOnnxOfflineRecognizer *asr=SherpaOnnxCreateOfflineRecognizer(&cfg);
    if(!asr)return 3;
    uint32_t header[2];
    while(fread(header,sizeof(header),1,stdin)==1){
        uint32_t n=header[0];
        if(!n||n>LIMIT||header[1]>1)return 2;
        int16_t block[4096];
        for(uint32_t offset=0;offset<n;){
            uint32_t count=n-offset<4096?n-offset:4096;
            if(fread(block,sizeof(*block),count,stdin)!=count)return 2;
            for(uint32_t i=0;i<count;i++)pcm[offset++]=block[i]/32768.0f;
        }
        const SherpaOnnxOfflineStream *stream=SherpaOnnxCreateOfflineStream(asr);
        if(!stream)return 4;
        SherpaOnnxOfflineStreamSetOption(stream,"language",header[1]?"en":"auto");
        SherpaOnnxAcceptWaveformOffline(stream,16000,pcm,n);
        SherpaOnnxDecodeOfflineStream(asr,stream);
        const SherpaOnnxOfflineRecognizerResult *result=SherpaOnnxGetOfflineStreamResult(stream);
        if(!result)return 5;
        printf("%s\n",result->text?result->text:"");
        fflush(stdout);
        SherpaOnnxDestroyOfflineRecognizerResult(result);
        SherpaOnnxDestroyOfflineStream(stream);
        memset(pcm,0,n*sizeof(float));
        memset(block,0,sizeof block);
    }
    SherpaOnnxDestroyOfflineRecognizer(asr);
    return 0;
}
